"""Regression tests preserving exact Week 0 NIFTY 500 stratified sampling results."""

from __future__ import annotations

import csv
from pathlib import Path

from research.data_pipeline.universe import (
    load_constituents,
    stratified_sample,
    write_breakdown_csv,
    write_selected_csv,
)


REPO_ROOT = Path(__file__).resolve().parents[2]


def test_week0_seed42_matches_processed_golden(tmp_path: Path) -> None:
    raw_csv = REPO_ROOT / "data" / "raw" / "ind_nifty500list.csv"
    golden_selected = (REPO_ROOT / "data" / "processed" / "selected_50.csv").read_text(encoding="utf-8").splitlines()
    golden_breakdown = (REPO_ROOT / "data" / "processed" / "sector_breakdown.csv").read_text(encoding="utf-8").splitlines()

    constituents = load_constituents(raw_csv)
    assert len(constituents) == 500

    allocations, selected = stratified_sample(constituents, sample_size=50, seed=42)
    assert len(selected) == 50
    assert len({s.symbol for s in selected}) == 50
    assert sum(a.selected_count for a in allocations) == 50

    out_sel = tmp_path / "selected_50.csv"
    out_brk = tmp_path / "sector_breakdown.csv"
    write_selected_csv(out_sel, selected)
    write_breakdown_csv(out_brk, allocations)

    assert out_sel.read_text(encoding="utf-8").splitlines() == golden_selected
    assert out_brk.read_text(encoding="utf-8").splitlines() == golden_breakdown


def test_week0_invariant_to_input_row_order(tmp_path: Path) -> None:
    raw_csv = REPO_ROOT / "data" / "raw" / "ind_nifty500list.csv"
    with raw_csv.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))

    reversed_csv = tmp_path / "reversed_nifty500.csv"
    with reversed_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(rows[0])
        writer.writerows(reversed(rows[1:]))

    _, sel_orig = stratified_sample(load_constituents(raw_csv), sample_size=50, seed=42)
    _, sel_rev = stratified_sample(load_constituents(reversed_csv), sample_size=50, seed=42)
    assert [s.symbol for s in sel_orig] == [s.symbol for s in sel_rev]
