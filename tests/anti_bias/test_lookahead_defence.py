"""Adversarial anti-look-ahead-bias and chronological data isolation tests."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any

from research.backtester.data_handler import split_chronological
from research.backtester.engine import BacktestEngine
from research.backtester.execution import ExecutionConfig
from research.backtester.models import Bar
from research.strategies.base import Strategy
from research.strategies.momentum import MomentumStrategy
from research.strategies.sma_crossover import SmaThresholdStrategy


def _build_series(symbol: str, n_days: int = 25) -> list[Bar]:
    bars: list[Bar] = []
    cur = date(2026, 1, 5)
    price = 100.0
    for i in range(n_days):
        while cur.weekday() >= 5:
            cur += timedelta(days=1)
        delta = ((i * 7) % 11 - 5) * 0.8
        open_p = round(price, 2)
        close_p = round(max(10.0, price + delta), 2)
        bars.append(
            Bar(
                date_str=cur.isoformat(),
                parsed_date=cur,
                symbol=symbol,
                open_price=open_p,
                high_price=round(max(open_p, close_p) + 1.5, 2),
                low_price=round(max(1.0, min(open_p, close_p) - 1.5), 2),
                close_price=close_p,
                volume=50_000 + i * 1000,
            )
        )
        price = close_p
        cur += timedelta(days=1)
    return bars


def _prefix_state(result, cutoff_index: int) -> list[tuple]:
    return [
        (
            snap.date_str,
            round(snap.cash, 6),
            dict(snap.positions),
            round(snap.equity, 6),
            dict(snap.signals),
        )
        for snap in result.snapshots[: cutoff_index + 1]
    ]


def test_future_price_mutation_cannot_alter_past_signals_or_trades() -> None:
    """Adversarial test: wildly mutate all bars after cutoff T and verify prefix [0..T] is identical."""
    base_bars = _build_series("SYNTH", n_days=25)
    cutoff_idx = 11  # Day 12 (0-based 11)
    cutoff_date = base_bars[cutoff_idx].date_str

    mutated_10x = [
        b
        if idx <= cutoff_idx
        else Bar(
            date_str=b.date_str,
            parsed_date=b.parsed_date,
            symbol=b.symbol,
            open_price=round(b.open_price * 10.0, 2),
            high_price=round(b.high_price * 10.0, 2),
            low_price=round(b.low_price * 10.0, 2),
            close_price=round(b.close_price * 10.0, 2),
            volume=999_999,
        )
        for idx, b in enumerate(base_bars)
    ]
    mutated_crash = [
        b
        if idx <= cutoff_idx
        else Bar(
            date_str=b.date_str,
            parsed_date=b.parsed_date,
            symbol=b.symbol,
            open_price=round(b.open_price * 0.05, 2),
            high_price=round(b.high_price * 0.05, 2),
            low_price=round(b.low_price * 0.05, 2),
            close_price=round(b.close_price * 0.05, 2),
            volume=1,
        )
        for idx, b in enumerate(base_bars)
    ]
    truncated = base_bars[: cutoff_idx + 1]

    engine = BacktestEngine(ExecutionConfig(fee_rate=0.001, slippage_bps=5.0))
    for strategy in (
        SmaThresholdStrategy(symbols=["SYNTH"], window=3, target_shares=5),
        MomentumStrategy(symbols=["SYNTH"], lookback=4, threshold_pct=0.25, target_shares=5),
    ):
        res_base = engine.run({"SYNTH": base_bars}, strategy, initial_cash=10_000.0)
        res_10x = engine.run({"SYNTH": mutated_10x}, strategy, initial_cash=10_000.0)
        res_crash = engine.run({"SYNTH": mutated_crash}, strategy, initial_cash=10_000.0)
        res_trunc = engine.run({"SYNTH": truncated}, strategy, initial_cash=10_000.0)

        expected_prefix = _prefix_state(res_base, cutoff_idx)
        assert _prefix_state(res_10x, cutoff_idx) == expected_prefix
        assert _prefix_state(res_crash, cutoff_idx) == expected_prefix
        assert _prefix_state(res_trunc, cutoff_idx) == expected_prefix

        fills_base = [f for f in res_base.trades if f.date_str <= cutoff_date]
        assert [f for f in res_10x.trades if f.date_str <= cutoff_date] == fills_base
        assert [f for f in res_crash.trades if f.date_str <= cutoff_date] == fills_base
        assert res_trunc.trades == fills_base


def test_engine_enforces_strict_causal_history_slice() -> None:
    """Verify Strategy.on_close never receives any bar beyond day_index."""
    bars = _build_series("SYNTH", n_days=10)
    observed_lengths: list[tuple[int, int, str]] = []

    class CausalAuditStrategy(Strategy):
        @property
        def name(self) -> str:
            return "causal_audit"

        def declare_config(self) -> dict[str, Any]:
            return {}

        def on_close(
            self,
            day_index: int,
            visible_history: Mapping[str, Sequence[Bar]],
            current_positions: Mapping[str, int],
        ) -> tuple[dict[str, int], dict[str, str]]:
            hist = visible_history["SYNTH"]
            observed_lengths.append((day_index, len(hist), hist[-1].date_str))
            return {"SYNTH": 0}, {"SYNTH": "Audited"}

    BacktestEngine().run({"SYNTH": bars}, CausalAuditStrategy(), initial_cash=1000.0)
    assert observed_lengths == [(i, i + 1, bars[i].date_str) for i in range(len(bars))]


def test_chronological_split_has_zero_leakage() -> None:
    bars = _build_series("SYNTH", n_days=25)
    train_end = bars[11].date_str
    val_end = bars[17].date_str
    build, choose, test = split_chronological({"SYNTH": bars}, train_end=train_end, validation_end=val_end)

    assert len(build["SYNTH"]) == 12
    assert len(choose["SYNTH"]) == 6
    assert len(test["SYNTH"]) == 7
    assert max(b.parsed_date for b in build["SYNTH"]) < min(b.parsed_date for b in choose["SYNTH"])
    assert max(b.parsed_date for b in choose["SYNTH"]) < min(b.parsed_date for b in test["SYNTH"])
