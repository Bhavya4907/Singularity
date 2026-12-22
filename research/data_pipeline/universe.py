"""Stratified Random Sampling of NIFTY 500 constituents by sector."""

from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


REQUIRED_COLUMNS = ("Company Name", "Industry", "Symbol", "Series", "ISIN Code")
SOURCE_URL = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"


@dataclass(frozen=True)
class Constituent:
    """One constituent company from the NIFTY 500 list."""

    company_name: str
    industry: str
    symbol: str
    series: str
    isin_code: str


@dataclass(frozen=True)
class SectorAllocation:
    """Universe count, proportional quota, and sampled count for one sector."""

    industry: str
    total_count: int
    total_pct: float
    exact_quota: float
    selected_count: int
    selected_pct: float


def load_constituents(csv_path: Path) -> list[Constituent]:
    """Read and validate a NIFTY 500 constituent CSV file."""
    if not csv_path.is_file():
        raise FileNotFoundError(f"Missing constituent file: {csv_path}")

    constituents: list[Constituent] = []
    seen_symbols: set[str] = set()
    seen_isins: set[str] = set()

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("Constituent CSV is empty")
        cleaned_fields = [col.strip() for col in reader.fieldnames]
        if any(req not in cleaned_fields for req in REQUIRED_COLUMNS):
            raise ValueError(
                f"CSV header missing required columns {REQUIRED_COLUMNS!r}; got {cleaned_fields!r}"
            )

        for row_idx, row in enumerate(reader, start=2):
            normalized = {k.strip(): (v or "").strip() for k, v in row.items() if k is not None}
            company = normalized["Company Name"]
            industry = normalized["Industry"]
            symbol = normalized["Symbol"]
            series = normalized["Series"]
            isin = normalized["ISIN Code"]

            if not (company and industry and symbol and isin):
                raise ValueError(f"Incomplete record on CSV line {row_idx}")
            if symbol in seen_symbols:
                raise ValueError(f"Duplicate symbol '{symbol}' on CSV line {row_idx}")
            if isin in seen_isins:
                raise ValueError(f"Duplicate ISIN '{isin}' on CSV line {row_idx}")

            seen_symbols.add(symbol)
            seen_isins.add(isin)
            constituents.append(
                Constituent(
                    company_name=company,
                    industry=industry,
                    symbol=symbol,
                    series=series,
                    isin_code=isin,
                )
            )

    if not constituents:
        raise ValueError("No companies found in constituent CSV")
    return constituents


def allocate_sector_quotas(
    grouped: dict[str, list[Constituent]],
    sample_size: int,
) -> list[SectorAllocation]:
    """Compute proportional sector quotas using exact Largest Remainder apportionment."""
    total_companies = sum(len(items) for items in grouped.values())
    if not (1 <= sample_size <= total_companies):
        raise ValueError(
            f"Sample size {sample_size} must be between 1 and total companies ({total_companies})"
        )

    ordered_sectors = sorted(grouped.keys(), key=lambda sec: (-len(grouped[sec]), sec))

    bases: dict[str, int] = {}
    remainders: dict[str, int] = {}
    for sec in ordered_sectors:
        sec_count = len(grouped[sec])
        numerator = sec_count * sample_size
        bases[sec] = numerator // total_companies
        remainders[sec] = numerator % total_companies

    remaining_slots = sample_size - sum(bases.values())
    tie_order = sorted(
        ordered_sectors,
        key=lambda sec: (-remainders[sec], -len(grouped[sec]), sec),
    )

    counts = dict(bases)
    for sec in tie_order:
        if remaining_slots == 0:
            break
        if counts[sec] < len(grouped[sec]):
            counts[sec] += 1
            remaining_slots -= 1

    if remaining_slots != 0 or sum(counts.values()) != sample_size:
        raise RuntimeError("Failed to apportion exact sample size across sectors")

    allocations: list[SectorAllocation] = []
    for sec in ordered_sectors:
        sec_count = len(grouped[sec])
        sel_count = counts[sec]
        allocations.append(
            SectorAllocation(
                industry=sec,
                total_count=sec_count,
                total_pct=100.0 * sec_count / total_companies,
                exact_quota=sec_count * sample_size / total_companies,
                selected_count=sel_count,
                selected_pct=100.0 * sel_count / sample_size,
            )
        )
    return allocations


def stratified_sample(
    constituents: list[Constituent],
    sample_size: int = 50,
    seed: int = 42,
) -> tuple[list[SectorAllocation], list[Constituent]]:
    """Group constituents by sector and draw a seeded stratified random sample."""
    grouped: dict[str, list[Constituent]] = defaultdict(list)
    for item in constituents:
        grouped[item.industry].append(item)

    for sec in grouped:
        grouped[sec].sort(key=lambda c: c.symbol)

    allocations = allocate_sector_quotas(grouped, sample_size)
    rng = random.Random(seed)

    selected: list[Constituent] = []
    for alloc in allocations:
        if alloc.selected_count > 0:
            picks = rng.sample(grouped[alloc.industry], alloc.selected_count)
            selected.extend(picks)

    selected.sort(key=lambda c: (c.industry, c.symbol))
    return allocations, selected


def write_selected_csv(out_path: Path, selected: list[Constituent]) -> None:
    """Write the sampled companies to CSV."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Industry", "Symbol", "Company Name", "Series", "ISIN Code"])
        for item in selected:
            writer.writerow(
                [item.industry, item.symbol, item.company_name, item.series, item.isin_code]
            )


def write_breakdown_csv(out_path: Path, allocations: list[SectorAllocation]) -> None:
    """Write the per-sector quota and sample breakdown to CSV."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "Industry",
                "Total_Count",
                "Total_Pct",
                "Exact_Quota",
                "Selected_Count",
                "Selected_Pct",
            ]
        )
        for alloc in allocations:
            writer.writerow(
                [
                    alloc.industry,
                    alloc.total_count,
                    f"{alloc.total_pct:.2f}",
                    f"{alloc.exact_quota:.2f}",
                    alloc.selected_count,
                    f"{alloc.selected_pct:.2f}",
                ]
            )


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="NIFTY 500 Stratified Random Sampler")
    parser.add_argument(
        "--input", type=Path, default=Path("data/raw/ind_nifty500list.csv"), help="Input CSV"
    )
    parser.add_argument("--sample-size", type=int, default=50, help="Target sample count")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument(
        "--out-csv", type=Path, default=Path("data/processed/selected_50.csv"), help="Output CSV"
    )
    parser.add_argument(
        "--breakdown-csv",
        type=Path,
        default=Path("data/processed/sector_breakdown.csv"),
        help="Breakdown CSV",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        constituents = load_constituents(args.input)
        allocations, selected = stratified_sample(constituents, args.sample_size, args.seed)
        write_selected_csv(args.out_csv, selected)
        write_breakdown_csv(args.breakdown_csv, allocations)
    except (FileNotFoundError, ValueError, RuntimeError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    print(f"Sampled {len(selected)} companies from {len(constituents)} (seed={args.seed}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
