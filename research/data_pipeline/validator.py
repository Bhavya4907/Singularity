"""OHLCV dataset validation, anomaly detection, and missing-weekday diagnostics."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any

import pandas as pd

from research.backtester.data_handler import (
    parse_iso_date,
    parse_optional_volume,
    parse_positive_price,
)


@dataclass(frozen=True)
class DataQualityReport:
    """Audit report for an ingested OHLCV dataset."""

    symbols: list[str]
    row_count: int
    start_date: str
    end_date: str
    duplicate_rows_detected: int
    invalid_rows_detected: int
    missing_weekdays_by_symbol: dict[str, list[str]]
    is_valid: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _find_missing_weekdays(dates: list[date]) -> list[str]:
    if len(dates) < 2:
        return []
    present = set(dates)
    missing: list[str] = []
    cur = dates[0]
    end = dates[-1]
    while cur <= end:
        if cur.weekday() < 5 and cur not in present:
            missing.append(cur.isoformat())
        cur += timedelta(days=1)
    return missing


def validate_and_clean_ohlcv(
    raw_df: pd.DataFrame,
    default_symbol: str = "ASSET",
    strict: bool = True,
) -> tuple[pd.DataFrame, DataQualityReport]:
    """
    Validate raw OHLCV records and return a normalized DataFrame plus quality diagnostics.

    Schema of cleaned DataFrame: date (str YYYY-MM-DD), ticker (str),
    open (float64), high (float64), low (float64), close (float64), volume (int64).
    """
    if raw_df.empty:
        raise ValueError("Raw OHLCV table is empty")

    df = raw_df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "symbol" in df.columns and "ticker" not in df.columns:
        df = df.rename(columns={"symbol": "ticker"})

    if "date" not in df.columns or "open" not in df.columns or "close" not in df.columns:
        raise ValueError(f"Missing required columns in {list(df.columns)}")

    has_ticker = "ticker" in df.columns
    has_hl = "high" in df.columns and "low" in df.columns
    has_vol = "volume" in df.columns

    cleaned_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, date]] = set()
    duplicates = 0
    invalids = 0

    for idx, row in df.iterrows():
        line_label = f"row {idx}"
        try:
            date_str = str(row["date"]).strip()
            parsed_dt = parse_iso_date(date_str)
            ticker = str(row["ticker"]).strip() if has_ticker else default_symbol
            if not ticker or ticker.lower() == "nan":
                raise ValueError(f"Missing ticker at {line_label}")

            open_p = parse_positive_price(str(row["open"]), date_str)
            close_p = parse_positive_price(str(row["close"]), date_str)
            if has_hl:
                high_p = parse_positive_price(str(row["high"]), date_str)
                low_p = parse_positive_price(str(row["low"]), date_str)
            else:
                high_p = max(open_p, close_p)
                low_p = min(open_p, close_p)

            if high_p + 1e-9 < max(open_p, close_p) or low_p - 1e-9 > min(open_p, close_p):
                raise ValueError(f"Inconsistent OHLC bounds on {date_str} for {ticker}")

            volume = parse_optional_volume(str(row["volume"]), date_str) if has_vol else 0
        except ValueError:
            if strict:
                raise
            invalids += 1
            continue

        key = (ticker, parsed_dt)
        if key in seen_keys:
            if strict:
                raise ValueError(f"Duplicate timestamp detected for {ticker}: {date_str}")
            duplicates += 1
            continue
        seen_keys.add(key)

        cleaned_rows.append(
            {
                "date": date_str,
                "ticker": ticker,
                "open": float(open_p),
                "high": float(high_p),
                "low": float(low_p),
                "close": float(close_p),
                "volume": int(volume),
                "_parsed_date": parsed_dt,
            }
        )

    if not cleaned_rows:
        raise ValueError("No valid OHLCV rows remained after validation")

    cleaned_df = pd.DataFrame(cleaned_rows)
    # Sort strictly oldest-first per ticker without mutating values.
    cleaned_df = cleaned_df.sort_values(["ticker", "_parsed_date"]).reset_index(drop=True)

    missing_by_sym: dict[str, list[str]] = {}
    for sym, group in cleaned_df.groupby("ticker", sort=True):
        missing = _find_missing_weekdays(list(group["_parsed_date"]))
        if missing:
            missing_by_sym[str(sym)] = missing

    cleaned_df = cleaned_df.drop(columns=["_parsed_date"])

    report = DataQualityReport(
        symbols=sorted(cleaned_df["ticker"].unique().tolist()),
        row_count=int(len(cleaned_df)),
        start_date=str(cleaned_df["date"].min()),
        end_date=str(cleaned_df["date"].max()),
        duplicate_rows_detected=duplicates,
        invalid_rows_detected=invalids,
        missing_weekdays_by_symbol=missing_by_sym,
        is_valid=(duplicates == 0 and invalids == 0),
    )
    return cleaned_df, report
