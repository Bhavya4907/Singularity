"""Regression tests preserving all 8 Guide 02 Limit Order Book cases in Python and C++17."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from exchange.cpp_runner import resolve_or_build_orderbook_binary, run_cpp_guide02
from exchange.python_book import OrderBook, run_guide02_file
from ui.backend.app import app


REPO_ROOT = Path(__file__).resolve().parents[2]
G2_DIR = REPO_ROOT / "tests" / "fixtures" / "guide02"

GUIDE02_CASES = [
    ("main", G2_DIR / "orders.txt", G2_DIR / "expected.txt"),
    ("empty", G2_DIR / "tests" / "empty" / "orders.txt", G2_DIR / "tests" / "empty" / "expected.txt"),
    ("no_cross", G2_DIR / "tests" / "no_cross" / "orders.txt", G2_DIR / "tests" / "no_cross" / "expected.txt"),
    ("fifo", G2_DIR / "tests" / "fifo" / "orders.txt", G2_DIR / "tests" / "fifo" / "expected.txt"),
    ("levels", G2_DIR / "tests" / "levels" / "orders.txt", G2_DIR / "tests" / "levels" / "expected.txt"),
    ("cancel", G2_DIR / "tests" / "cancel" / "orders.txt", G2_DIR / "tests" / "cancel" / "expected.txt"),
    ("sweep", G2_DIR / "tests" / "sweep" / "orders.txt", G2_DIR / "tests" / "sweep" / "expected.txt"),
    ("my_test", G2_DIR / "tests" / "my_test" / "orders.txt", G2_DIR / "tests" / "my_test" / "expected.txt"),
]


@pytest.mark.parametrize("case_name,orders_path,expected_path", GUIDE02_CASES)
def test_guide02_python_and_cpp_match_expected(
    case_name: str, orders_path: Path, expected_path: Path
) -> None:
    expected = [l.strip() for l in expected_path.read_text(encoding="utf-8").splitlines() if l.strip()]

    py_lines = run_guide02_file(orders_path)
    assert py_lines == expected, f"Python mismatch in {case_name}"

    cpp_rc, cpp_lines, cpp_err = run_cpp_guide02(orders_path)
    assert cpp_rc == 0, f"C++ failed in {case_name}: {cpp_err}"
    assert cpp_lines == expected, f"C++ mismatch in {case_name}"


def test_order_book_middle_queue_cancel_and_bad_input() -> None:
    book = OrderBook()
    book.submit_order("L", "O1", "S", 100, 2)
    book.submit_order("L", "O2", "S", 100, 3)
    book.submit_order("L", "O3", "S", 100, 4)
    assert book.depth_at("S", 100) == 9

    cancel_evs = book.cancel_order("O2")
    assert [e.format_guide02() for e in cancel_evs] == ["CANCEL O2 3"]
    assert book.depth_at("S", 100) == 6

    fills = book.submit_order("M", "M1", "B", 0, 5)
    assert [e.format_guide02() for e in fills] == ["FILL M1 O1 100 2", "FILL M1 O3 100 3"]
    assert book.verify_invariants()

    with pytest.raises(ValueError):
        book.submit_order("L", "BAD", "B", 0, 5)


def test_guide02_cpp_binary_resolution() -> None:
    bin_path = resolve_or_build_orderbook_binary()
    assert bin_path.is_file()


def test_orderbook_ui_endpoints() -> None:
    client = TestClient(app)
    presets = client.get("/api/orderbook/presets")
    assert presets.status_code == 200
    assert "main" in presets.json()["presets"] and "my_test" in presets.json()["presets"]

    main_orders = presets.json()["presets"]["main"]["orders"]
    res = client.post("/api/orderbook/run", json={"orders_text": main_orders, "preset_id": "main"})
    assert res.status_code == 200
    body = res.json()
    assert body["parity_verified"] is True
    assert body["matches_expected"] is True
    assert body["totals"]["shares_traded"] == 17
    assert body["totals"]["money_traded"] == 1707
