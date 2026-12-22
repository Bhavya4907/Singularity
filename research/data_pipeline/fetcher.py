"""Historical OHLCV ingestion pipeline supporting local raw CSVs and remote endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

from research.data_pipeline.storage import DatasetCatalog, DatasetRecord
from research.data_pipeline.validator import validate_and_clean_ohlcv


def ingest_raw_csv(
    repo_root: Path,
    raw_csv_path: Path,
    dataset_id: str,
    source: str,
    default_symbol: str = "ASSET",
    start_date: str | None = None,
    end_date: str | None = None,
    strict: bool = True,
) -> DatasetRecord:
    """Ingest a preserved raw CSV, filter optional date bounds, validate, and register."""
    if not raw_csv_path.is_file():
        raise FileNotFoundError(f"Missing raw CSV file: {raw_csv_path}")

    raw_df = pd.read_csv(raw_csv_path, dtype=str)
    if start_date is not None and "date" in raw_df.columns:
        raw_df = raw_df[raw_df["date"].astype(str).str.strip() >= start_date]
    if end_date is not None and "date" in raw_df.columns:
        raw_df = raw_df[raw_df["date"].astype(str).str.strip() <= end_date]

    cleaned_df, report = validate_and_clean_ohlcv(
        raw_df, default_symbol=default_symbol, strict=strict
    )
    catalog = DatasetCatalog(repo_root)
    return catalog.register_dataset(
        dataset_id=dataset_id,
        cleaned_df=cleaned_df,
        quality_report=report,
        source=source,
        raw_path=raw_csv_path,
    )


def ingest_multi_csv_bundle(
    repo_root: Path,
    raw_csv_paths: list[Path],
    dataset_id: str,
    source: str,
    start_date: str | None = None,
    end_date: str | None = None,
    strict: bool = True,
) -> DatasetRecord:
    """Combine multiple symbol raw CSV files into one cleaned, versioned multi-symbol dataset."""
    frames: list[pd.DataFrame] = []
    for path in raw_csv_paths:
        if not path.is_file():
            raise FileNotFoundError(f"Missing raw CSV file: {path}")
        df = pd.read_csv(path, dtype=str)
        if "ticker" not in [c.strip().lower() for c in df.columns]:
            df["ticker"] = path.stem.replace("_raw", "").upper()
        frames.append(df)

    combined = pd.concat(frames, ignore_index=True)
    if start_date is not None and "date" in combined.columns:
        combined = combined[combined["date"].astype(str).str.strip() >= start_date]
    if end_date is not None and "date" in combined.columns:
        combined = combined[combined["date"].astype(str).str.strip() <= end_date]

    cleaned_df, report = validate_and_clean_ohlcv(combined, strict=strict)
    catalog = DatasetCatalog(repo_root)
    return catalog.register_dataset(
        dataset_id=dataset_id,
        cleaned_df=cleaned_df,
        quality_report=report,
        source=source,
        raw_path=raw_csv_paths[0].parent,
    )


def fetch_yahoo_ohlcv_to_raw(
    symbol: str,
    start_date: str,
    end_date: str,
    raw_dir: Path,
    timeout_sec: int = 15,
) -> Path:
    """
    Fetch historical daily OHLCV for an NSE symbol (e.g., SUNPHARMA -> SUNPHARMA.NS)
    using Yahoo Finance's public v8 chart endpoint without header spoofing.

    Saves raw JSON/CSV snapshot into raw_dir before cleaning.
    """
    nse_ticker = symbol if symbol.endswith(".NS") else f"{symbol}.NS"
    p1 = int(datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
    p2 = int(datetime.strptime(end_date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()) + 86400

    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{nse_ticker}"
        f"?period1={p1}&period2={p2}&interval=1d"
    )
    resp = requests.get(url, timeout=timeout_sec)
    if resp.status_code != 200:
        raise RuntimeError(
            f"Remote OHLCV fetch failed for {nse_ticker} with HTTP {resp.status_code}"
        )

    payload = resp.json()
    result = payload["chart"]["result"][0]
    timestamps = result.get("timestamp", [])
    quote = result["indicators"]["quote"][0]
    ist = timezone(timedelta(hours=5, minutes=30))

    rows = []
    clean_ticker = symbol.replace(".NS", "").upper()
    for i, ts in enumerate(timestamps):
        o, h, l, c, v = (
            quote["open"][i],
            quote["high"][i],
            quote["low"][i],
            quote["close"][i],
            quote["volume"][i],
        )
        if None in (o, h, l, c, v):
            continue
        day = datetime.fromtimestamp(ts, tz=ist).strftime("%Y-%m-%d")
        rows.append(
            {
                "date": day,
                "ticker": clean_ticker,
                "open": round(float(o), 2),
                "high": round(float(h), 2),
                "low": round(float(l), 2),
                "close": round(float(c), 2),
                "volume": int(v),
            }
        )

    if not rows:
        raise ValueError(f"No valid OHLCV bars returned for {nse_ticker}")

    raw_dir.mkdir(parents=True, exist_ok=True)
    out_path = raw_dir / f"{clean_ticker}_raw_{start_date}_{end_date}.csv"
    pd.DataFrame(rows).to_csv(out_path, index=False)
    return out_path
