"""Unit and integration tests for general multi-day, multi-symbol, slippage, and UI API."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from research.backtester.data_handler import load_csv_bars
from research.backtester.engine import BacktestEngine
from research.backtester.execution import ExecutionConfig
from research.backtester.models import Bar
from research.strategies.fixed_day import FixedDayStrategy
from research.strategies.momentum import MomentumStrategy
from research.strategies.sma_crossover import SmaThresholdStrategy
from ui.backend.app import app


REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_bars(symbol: str, closes: list[float], start: date = date(2026, 1, 5)) -> list[Bar]:
    bars: list[Bar] = []
    cur = start
    for idx, close_p in enumerate(closes):
        while cur.weekday() >= 5:
            cur += timedelta(days=1)
        open_p = close_p * (0.99 if idx % 2 == 0 else 1.01)
        bars.append(
            Bar(
                date_str=cur.isoformat(),
                parsed_date=cur,
                symbol=symbol,
                open_price=round(open_p, 2),
                high_price=round(max(open_p, close_p) * 1.01, 2),
                low_price=round(min(open_p, close_p) * 0.99, 2),
                close_price=round(close_p, 2),
                volume=100_000,
            )
        )
        cur += timedelta(days=1)
    return bars


def test_arbitrary_length_12_day_ohlcv_backtest() -> None:
    raw_path = REPO_ROOT / "data" / "raw" / "SUNPHARMA_raw.csv"
    bars_by_sym = load_csv_bars(raw_path)
    assert "SUNPHARMA" in bars_by_sym
    assert len(bars_by_sym["SUNPHARMA"]) == 12

    engine = BacktestEngine(ExecutionConfig(fee_rate=0.001, slippage_bps=5.0))
    res_sma = engine.run(
        bars_by_sym,
        SmaThresholdStrategy(symbols=["SUNPHARMA"], window=3, target_shares=5),
        initial_cash=20_000.0,
    )
    res_mom = engine.run(
        bars_by_sym,
        MomentumStrategy(symbols=["SUNPHARMA"], lookback=3, threshold_pct=0.5, target_shares=5),
        initial_cash=20_000.0,
    )
    res_fixed = engine.run(
        bars_by_sym,
        FixedDayStrategy(symbol="SUNPHARMA", buy_day=2, sell_day=10, shares=5),
        initial_cash=20_000.0,
    )

    assert len(res_sma.snapshots) == 12
    assert len(res_mom.snapshots) == 12
    assert len(res_fixed.snapshots) == 12
    assert res_fixed.metrics["total_slippage"] > 0.0
    assert res_fixed.metrics["num_round_trips"] == 1


def test_multi_symbol_portfolio_accounting() -> None:
    alpha = _make_bars("ALPHA", [100, 102, 105, 109, 112, 110, 106, 103, 101, 105])
    beta = _make_bars("BETA", [200, 198, 202, 206, 210, 215, 220, 218, 222, 226])

    res = BacktestEngine(ExecutionConfig(fee_rate=0.001)).run(
        {"ALPHA": alpha, "BETA": beta},
        SmaThresholdStrategy(window=3, target_shares=3),
        initial_cash=5000.0,
    )
    assert res.symbols == ["ALPHA", "BETA"]
    assert len(res.snapshots) == 10
    assert res.metrics["num_trades"] > 0
    assert res.metrics["turnover"] > 0.0
    assert "sharpe_ratio" in res.metrics
    assert "annualized_volatility_pct" in res.metrics


def test_refactored_fastapi_ui_endpoints() -> None:
    client = TestClient(app)

    assert client.get("/").status_code == 200
    ds = client.get("/api/datasets")
    assert ds.status_code == 200
    assert "sunpharma_raw" in ds.json()["datasets"]

    r_12d = client.post(
        "/api/backtest",
        json={
            "dataset": "sunpharma_raw",
            "engine": "python",
            "rule_mode": "momentum",
            "starting_cash": 15000.0,
            "target_shares": 5,
            "window": 3,
            "threshold_pct": 0.0,
            "fee_rate": 0.001,
            "slippage_bps": 2.0,
        },
    )
    assert r_12d.status_code == 200
    assert len(r_12d.json()["rows"]) == 12
    assert r_12d.json()["metrics"]["total_slippage"] > 0

    r_val = client.post("/api/validate")
    assert r_val.status_code == 200
    assert r_val.json()["all_passed"] is True

    r_uni = client.post("/api/universe/sample", json={"seed": 42, "sample_size": 50})
    assert r_uni.status_code == 200
    assert len(r_uni.json()["selected"]) == 50
