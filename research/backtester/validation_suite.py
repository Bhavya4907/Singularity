"""Reusable Week 1 adversarial validation suite (Tests 0, A-E, and negative-cash guard)."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from research.backtester.cpp_runner import run_cpp_week1
from research.backtester.week1_compat import format_week1_lines, run_week1_backtest


REPO_ROOT = Path(__file__).resolve().parents[2]
PRACTICE_DIR = REPO_ROOT / "tests" / "fixtures" / "week1_practice"
SUNPHARMA_DIR = REPO_ROOT / "tests" / "fixtures" / "week1_sunpharma"


def _run_python_week1_case(
    csv_path: Path,
    cash: float,
    buy_day: int,
    sell_day: int,
    shares: int,
    fee_rate: float,
) -> tuple[int, list[str], str]:
    try:
        res = run_week1_backtest(
            csv_path=csv_path,
            starting_cash=cash,
            buy_day=buy_day,
            sell_day=sell_day,
            shares=shares,
            fee_rate=fee_rate,
        )
        return 0, format_week1_lines(res), ""
    except (FileNotFoundError, ValueError) as exc:
        return 1, [], f"Error: {exc}"


def run_week1_validation_suite() -> dict[str, Any]:
    """Run Tests 0, A-E, out-of-order check, and negative-cash check in Python and C++."""
    practice_csv = PRACTICE_DIR / "lab_prices.csv"
    sunpharma_csv = SUNPHARMA_DIR / "lab_prices.csv"
    expected_lines = [
        line.strip()
        for line in (PRACTICE_DIR / "expected.txt").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    results: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        csv_b = tmp / "b.csv"
        csv_b.write_text(
            "date,open,close\n"
            "2026-01-05,100,100\n"
            "2026-01-06,100,100\n"
            "2026-01-07,100,100\n"
            "2026-01-08,100,100\n"
            "2026-01-09,100,100\n",
            encoding="utf-8",
        )
        csv_c = tmp / "c.csv"
        csv_c.write_text(
            "date,open,close\n"
            "2026-01-05,98,100\n"
            "2026-01-06,102,110\n"
            "2026-01-07,109,99\n"
            "2026-01-08,101,108.90\n"
            "2026-01-09,90,108.90\n",
            encoding="utf-8",
        )
        csv_d = tmp / "d.csv"
        csv_d.write_text(
            "date,open,close\n"
            "2026-01-05,98,100\n"
            "2026-01-06,102,110\n"
            "2026-01-07,109,0\n"
            "2026-01-08,101,108.90\n"
            "2026-01-09,110,108.90\n",
            encoding="utf-8",
        )
        csv_e_dup = tmp / "e_dup.csv"
        csv_e_dup.write_text(
            "date,open,close\n"
            "2026-01-05,98,100\n"
            "2026-01-06,102,110\n"
            "2026-01-06,102,110\n"
            "2026-01-07,109,99\n"
            "2026-01-08,101,108.90\n"
            "2026-01-09,110,108.90\n",
            encoding="utf-8",
        )
        csv_e_order = tmp / "e_order.csv"
        csv_e_order.write_text(
            "date,open,close\n"
            "2026-01-05,98,100\n"
            "2026-01-07,109,99\n"
            "2026-01-06,102,110\n"
            "2026-01-08,101,108.90\n"
            "2026-01-09,110,108.90\n",
            encoding="utf-8",
        )

        positive_cases = [
            ("0", "Baseline practice match", practice_csv, 1000.0, 2, 5, 5, 0.001, "Matches expected.txt (1038.94)"),
            ("A", "Fee rate = 0", practice_csv, 1000.0, 2, 5, 5, 0.0, "Final equity 1040.00"),
            ("B", "All prices = 100", csv_b, 1000.0, 2, 5, 5, 0.001, "Final equity 999.00"),
            ("C", "Last open 110 -> 90 (look-ahead check)", csv_c, 1000.0, 2, 5, 5, 0.001, "Days 1-4 unchanged; final equity 939.04"),
        ]

        for test_id, desc, path, cash, buy_d, sell_d, sh, rate, expected_desc in positive_cases:
            py_rc, py_lines, py_err = _run_python_week1_case(path, cash, buy_d, sell_d, sh, rate)
            cpp_rc, cpp_lines, cpp_err = run_cpp_week1(path, cash, buy_d, sell_d, sh, rate)
            passed = py_rc == 0 and cpp_rc == 0 and py_lines == cpp_lines
            if test_id == "0":
                passed = passed and py_lines == expected_lines
            elif test_id == "A":
                passed = passed and py_lines[-1].split()[5] == "1040.00"
            elif test_id == "B":
                passed = passed and py_lines[-1].split()[5] == "999.00"
            elif test_id == "C":
                passed = passed and py_lines[:4] == expected_lines[:4] and py_lines[-1].split()[5] == "939.04"

            got_desc = f"Final equity {py_lines[-1].split()[5]}" if py_lines else (py_err or cpp_err)
            if test_id == "0" and passed:
                got_desc = "0 diff vs expected.txt (Python & C++)"
            elif test_id == "C" and passed:
                got_desc = "Days 1-4 identical; final equity 939.04"

            results.append(
                {
                    "id": test_id,
                    "name": desc,
                    "expected": expected_desc,
                    "python": got_desc if py_rc == 0 else py_err,
                    "cpp": got_desc if cpp_rc == 0 else cpp_err,
                    "passed": passed,
                }
            )

        error_cases = [
            ("D", "Day 3 close = 0", csv_d, 1000.0, 2, 5, 5, "Bad price on 2026-01-07"),
            ("E", "Duplicate Day 2 row (Bug E fix)", csv_e_dup, 1000.0, 2, 5, 5, "Duplicate date detected"),
            ("E2", "Out-of-order dates", csv_e_order, 1000.0, 2, 5, 5, "oldest-first"),
            ("NEG", "Negative cash prevention (SUNPHARMA ₹5k)", sunpharma_csv, 5000.0, 1, 4, 4, "Insufficient cash"),
        ]

        for test_id, desc, path, cash, buy_d, sell_d, sh, must_contain in error_cases:
            py_rc, _, py_err = _run_python_week1_case(path, cash, buy_d, sell_d, sh, 0.001)
            cpp_rc, _, cpp_err = run_cpp_week1(path, cash, buy_d, sell_d, sh, 0.001)
            passed = py_rc != 0 and cpp_rc != 0 and must_contain in py_err and must_contain in cpp_err
            results.append(
                {
                    "id": test_id,
                    "name": desc,
                    "expected": f"Reject with '{must_contain}'",
                    "python": py_err,
                    "cpp": cpp_err,
                    "passed": passed,
                }
            )

    return {"all_passed": all(r["passed"] for r in results), "results": results}
