"""Regression tests preserving exact Week 1 Python, C++, and validation results."""

from __future__ import annotations

from pathlib import Path

import pytest

from research.backtester.cpp_runner import resolve_or_build_cpp_binary, run_cpp_week1
from research.backtester.data_handler import load_csv_bars
from research.backtester.engine import BacktestEngine
from research.backtester.execution import ExecutionConfig
from research.backtester.validation_suite import run_week1_validation_suite
from research.backtester.week1_compat import format_week1_lines, run_week1_backtest
from research.strategies.sma_crossover import SmaThresholdStrategy


REPO_ROOT = Path(__file__).resolve().parents[2]
PRACTICE_DIR = REPO_ROOT / "tests" / "fixtures" / "week1_practice"
SUNPHARMA_DIR = REPO_ROOT / "tests" / "fixtures" / "week1_sunpharma"


def test_practice_lab_python_and_cpp_match_expected() -> None:
    expected = (PRACTICE_DIR / "expected.txt").read_text(encoding="utf-8").splitlines()
    csv_path = PRACTICE_DIR / "lab_prices.csv"

    py_res = run_week1_backtest(
        csv_path=csv_path,
        starting_cash=1000.0,
        buy_day=2,
        sell_day=5,
        shares=5,
        fee_rate=0.001,
    )
    py_lines = format_week1_lines(py_res)
    assert py_lines == expected
    assert py_res.metrics["final_equity"] == 1038.94
    assert py_res.metrics["total_fees"] == 1.06

    cpp_rc, cpp_lines, cpp_err = run_cpp_week1(
        csv_path=csv_path,
        cash=1000.0,
        buy_day=2,
        sell_day=5,
        shares=5,
        fee_rate=0.001,
    )
    assert cpp_rc == 0, cpp_err
    assert cpp_lines == expected


def test_sunpharma_submission_python_and_cpp_match_actual() -> None:
    actual = (SUNPHARMA_DIR / "actual.txt").read_text(encoding="utf-8-sig").splitlines()
    csv_path = SUNPHARMA_DIR / "lab_prices.csv"

    py_res = run_week1_backtest(
        csv_path=csv_path,
        starting_cash=10000.0,
        buy_day=1,
        sell_day=4,
        shares=4,
        fee_rate=0.001,
    )
    py_lines = format_week1_lines(py_res)
    assert py_lines == actual
    assert py_res.metrics["final_equity"] == 10151.55
    assert py_res.metrics["total_fees"] == 15.25

    cpp_rc, cpp_lines, cpp_err = run_cpp_week1(
        csv_path=csv_path,
        cash=10000.0,
        buy_day=1,
        sell_day=4,
        shares=4,
        fee_rate=0.001,
    )
    assert cpp_rc == 0, cpp_err
    assert cpp_lines == actual


def test_backtesting_101_rule_b_matches_hand_calculation() -> None:
    # Backtesting 101 Section 4: Rule B on practice 5 days loses ₹6.05 -> ₹993.95.
    bars = load_csv_bars(PRACTICE_DIR / "lab_prices.csv", default_symbol="PRACTICE")
    res = BacktestEngine(ExecutionConfig(fee_rate=0.001)).run(
        bars_by_symbol=bars,
        strategy=SmaThresholdStrategy(symbols=["PRACTICE"], window=3, target_shares=5),
        initial_cash=1000.0,
    )
    assert res.metrics["final_equity"] == 993.95
    assert res.metrics["total_fees"] == 0.55


def test_full_week1_adversarial_validation_suite() -> None:
    suite = run_week1_validation_suite()
    assert suite["all_passed"] is True, suite["results"]


def test_cross_platform_cpp_binary_resolution() -> None:
    bin_path = resolve_or_build_cpp_binary()
    assert bin_path.is_file()


def test_week1_rejects_short_or_long_csv(tmp_path: Path) -> None:
    four_day = tmp_path / "four.csv"
    four_day.write_text(
        "date,open,close\n"
        "2026-01-05,98,100\n"
        "2026-01-06,102,110\n"
        "2026-01-07,109,99\n"
        "2026-01-08,101,108.90\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Expected exactly 5"):
        run_week1_backtest(four_day)
