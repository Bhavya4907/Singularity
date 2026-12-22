"""General-purpose OHLCV data validation, loading, and chronological splitting."""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd

from research.backtester.models import Bar


def parse_iso_date(raw_date: str) -> date:
    """Validate strict YYYY-MM-DD calendar date format."""
    cleaned = raw_date.strip()
    if (
        len(cleaned) != 10
        or cleaned[4] != "-"
        or cleaned[7] != "-"
        or not (cleaned[:4].isdigit() and cleaned[5:7].isdigit() and cleaned[8:10].isdigit())
    ):
        raise ValueError(f"Invalid date format '{raw_date}': expected YYYY-MM-DD")
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date '{raw_date}'") from exc


def parse_positive_price(raw_value: str, day_label: str) -> float:
    """Parse a plain finite positive price string or raise ValueError."""
    cleaned = raw_value.strip()
    if not cleaned or "," in cleaned or "₹" in cleaned or "_" in cleaned:
        raise ValueError(f"Bad price on {day_label}")
    try:
        value = float(cleaned)
    except ValueError as exc:
        raise ValueError(f"Bad price on {day_label}") from exc
    if not (math.isfinite(value) and value > 0.0):
        raise ValueError(f"Bad price on {day_label}")
    return value


def parse_optional_volume(raw_value: str, day_label: str) -> int:
    """Parse a non-negative integer volume."""
    cleaned = raw_value.strip()
    if not cleaned or "," in cleaned or "_" in cleaned:
        raise ValueError(f"Bad volume on {day_label}")
    try:
        vol = int(cleaned)
    except ValueError as exc:
        raise ValueError(f"Bad volume on {day_label}") from exc
    if vol < 0:
        raise ValueError(f"Bad volume on {day_label}")
    return vol


def load_csv_bars(
    csv_path: Path,
    default_symbol: str = "ASSET",
    expected_days: int | None = None,
) -> dict[str, list[Bar]]:
    """
    Load and validate 3-column (date,open,close) or 7-column OHLCV CSV files.

    Supports arbitrary date ranges unless expected_days is explicitly provided
    (used for strict Week 1 compatibility).
    """
    if not csv_path.is_file():
        raise FileNotFoundError(f"Missing price file: {csv_path}")

    bars_by_symbol: dict[str, list[Bar]] = defaultdict(list)
    seen_dates: dict[str, set[date]] = defaultdict(set)
    prev_dates: dict[str, date] = {}

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header is None:
            raise ValueError("Price file is empty")

        cols = [c.strip().lower() for c in header]
        if cols == ["date", "open", "close"]:
            schema = "simple3"
        elif cols == ["date", "ticker", "open", "high", "low", "close", "volume"]:
            schema = "ohlcv7"
        elif cols == ["date", "open", "high", "low", "close", "volume"]:
            schema = "ohlcv6"
        else:
            raise ValueError(
                f"Unsupported CSV header {header!r}: expected ['date','open','close'] "
                "or OHLCV columns"
            )

        for row_num, fields in enumerate(reader, start=2):
            if not fields or all(not cell.strip() for cell in fields):
                raise ValueError(f"Blank row on CSV line {row_num}")
            if len(fields) != len(cols):
                raise ValueError(
                    f"Malformed row on CSV line {row_num}: expected {len(cols)} columns, got {len(fields)}"
                )

            if schema == "simple3":
                raw_date, raw_open, raw_close = fields
                symbol = default_symbol
                day_str = raw_date.strip()
                parsed = parse_iso_date(day_str)
                open_p = parse_positive_price(raw_open, day_str)
                close_p = parse_positive_price(raw_close, day_str)
                high_p = max(open_p, close_p)
                low_p = min(open_p, close_p)
                volume = None
            elif schema == "ohlcv6":
                raw_date, raw_open, raw_high, raw_low, raw_close, raw_vol = fields
                symbol = default_symbol
                day_str = raw_date.strip()
                parsed = parse_iso_date(day_str)
                open_p = parse_positive_price(raw_open, day_str)
                high_p = parse_positive_price(raw_high, day_str)
                low_p = parse_positive_price(raw_low, day_str)
                close_p = parse_positive_price(raw_close, day_str)
                volume = parse_optional_volume(raw_vol, day_str)
            else:
                raw_date, raw_sym, raw_open, raw_high, raw_low, raw_close, raw_vol = fields
                symbol = raw_sym.strip()
                if not symbol:
                    raise ValueError(f"Missing ticker on CSV line {row_num}")
                day_str = raw_date.strip()
                parsed = parse_iso_date(day_str)
                open_p = parse_positive_price(raw_open, day_str)
                high_p = parse_positive_price(raw_high, day_str)
                low_p = parse_positive_price(raw_low, day_str)
                close_p = parse_positive_price(raw_close, day_str)
                volume = parse_optional_volume(raw_vol, day_str)

            if high_p + 1e-9 < max(open_p, close_p) or low_p - 1e-9 > min(open_p, close_p):
                raise ValueError(f"Inconsistent OHLC bounds on {day_str} for {symbol}")

            if parsed in seen_dates[symbol]:
                raise ValueError(f"Duplicate date detected: {day_str}")
            if symbol in prev_dates and parsed <= prev_dates[symbol]:
                raise ValueError(
                    f"Dates must be strictly oldest-first: {day_str} follows {prev_dates[symbol].isoformat()}"
                )

            seen_dates[symbol].add(parsed)
            prev_dates[symbol] = parsed
            bars_by_symbol[symbol].append(
                Bar(
                    date_str=day_str,
                    parsed_date=parsed,
                    symbol=symbol,
                    open_price=open_p,
                    high_price=high_p,
                    low_price=low_p,
                    close_price=close_p,
                    volume=volume,
                )
            )

    if not bars_by_symbol:
        raise ValueError("Price file contains no data rows")

    if expected_days is not None:
        for sym, bars in bars_by_symbol.items():
            if len(bars) != expected_days:
                raise ValueError(
                    f"Expected exactly {expected_days} trading days, got {len(bars)} for {sym}"
                )

    return dict(bars_by_symbol)


def align_bars_by_date(bars_by_symbol: dict[str, list[Bar]]) -> tuple[list[str], dict[str, list[Bar]]]:
    """Align multi-symbol bars to their exact common sorted trading dates."""
    if not bars_by_symbol:
        raise ValueError("No symbol data provided")

    date_sets = [{b.date_str for b in bars} for bars in bars_by_symbol.values()]
    common_dates = sorted(set.intersection(*date_sets))
    if not common_dates:
        raise ValueError("No overlapping trading dates across symbols")

    aligned: dict[str, list[Bar]] = {}
    common_set = set(common_dates)
    for sym, bars in bars_by_symbol.items():
        aligned[sym] = [b for b in bars if b.date_str in common_set]
    return common_dates, aligned


def split_chronological(
    bars_by_symbol: dict[str, list[Bar]],
    train_end: str,
    validation_end: str,
) -> tuple[dict[str, list[Bar]], dict[str, list[Bar]], dict[str, list[Bar]]]:
    """Split each symbol's bars strictly chronologically into build, choose, and test sets."""
    train_cutoff = parse_iso_date(train_end)
    val_cutoff = parse_iso_date(validation_end)
    if val_cutoff <= train_cutoff:
        raise ValueError("validation_end must be strictly after train_end")

    build: dict[str, list[Bar]] = {}
    choose: dict[str, list[Bar]] = {}
    test: dict[str, list[Bar]] = {}

    for sym, bars in bars_by_symbol.items():
        build[sym] = [b for b in bars if b.parsed_date <= train_cutoff]
        choose[sym] = [b for b in bars if train_cutoff < b.parsed_date <= val_cutoff]
        test[sym] = [b for b in bars if b.parsed_date > val_cutoff]

    return build, choose, test


def load_parquet_bars(
    parquet_path: Path,
    default_symbol: str = "ASSET",
) -> dict[str, list[Bar]]:
    """Load validated OHLCV bars from a cleaned Parquet dataset into Bar objects."""
    if not parquet_path.is_file():
        raise FileNotFoundError(f"Missing Parquet file: {parquet_path}")

    df = pd.read_parquet(parquet_path, engine="pyarrow")
    if df.empty:
        raise ValueError("Parquet file contains no rows")

    cols = {str(c).strip().lower(): c for c in df.columns}
    if "date" not in cols or "open" not in cols or "close" not in cols:
        raise ValueError(f"Parquet missing required columns: {list(df.columns)}")

    bars_by_symbol: dict[str, list[Bar]] = defaultdict(list)
    seen_dates: dict[str, set[date]] = defaultdict(set)
    prev_dates: dict[str, date] = {}

    for _, row in df.iterrows():
        day_str = str(row[cols["date"]]).strip()
        parsed = parse_iso_date(day_str)
        symbol = str(row[cols["ticker"]]).strip() if "ticker" in cols else default_symbol
        open_p = parse_positive_price(str(row[cols["open"]]), day_str)
        close_p = parse_positive_price(str(row[cols["close"]]), day_str)
        high_p = (
            parse_positive_price(str(row[cols["high"]]), day_str)
            if "high" in cols
            else max(open_p, close_p)
        )
        low_p = (
            parse_positive_price(str(row[cols["low"]]), day_str)
            if "low" in cols
            else min(open_p, close_p)
        )
        volume = (
            parse_optional_volume(str(row[cols["volume"]]), day_str)
            if "volume" in cols
            else None
        )

        if parsed in seen_dates[symbol]:
            raise ValueError(f"Duplicate date detected: {day_str}")
        if symbol in prev_dates and parsed <= prev_dates[symbol]:
            raise ValueError(
                f"Dates must be strictly oldest-first: {day_str} follows {prev_dates[symbol].isoformat()}"
            )

        seen_dates[symbol].add(parsed)
        prev_dates[symbol] = parsed
        bars_by_symbol[symbol].append(
            Bar(
                date_str=day_str,
                parsed_date=parsed,
                symbol=symbol,
                open_price=open_p,
                high_price=high_p,
                low_price=low_p,
                close_price=close_p,
                volume=volume,
            )
        )

    return dict(bars_by_symbol)
