"""Causal lookback momentum strategy."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from research.backtester.models import Bar
from research.strategies.base import Strategy


class MomentumStrategy(Strategy):
    """Hold target_shares when trailing k-day close-to-close return exceeds threshold_pct."""

    def __init__(
        self,
        symbols: list[str] | None = None,
        lookback: int = 3,
        threshold_pct: float = 0.0,
        target_shares: int = 5,
    ) -> None:
        if lookback < 1:
            raise ValueError("Momentum lookback must be >= 1")
        if target_shares <= 0:
            raise ValueError("target_shares must be positive")
        self.symbols = symbols
        self.lookback = lookback
        self.threshold_pct = threshold_pct
        self.target_shares = target_shares

    @property
    def name(self) -> str:
        return f"momentum_{self.lookback}d"

    def declare_config(self) -> dict[str, Any]:
        return {
            "symbols": self.symbols,
            "lookback": self.lookback,
            "threshold_pct": self.threshold_pct,
            "target_shares": self.target_shares,
        }

    def required_lookback(self) -> int:
        return self.lookback + 1

    def on_close(
        self,
        day_index: int,
        visible_history: Mapping[str, Sequence[Bar]],
        current_positions: Mapping[str, int],
    ) -> tuple[dict[str, int], dict[str, str]]:
        active = self.symbols if self.symbols is not None else sorted(visible_history.keys())
        targets: dict[str, int] = dict(current_positions)
        signals: dict[str, str] = {}

        for sym in active:
            hist = visible_history[sym]
            if len(hist) <= self.lookback:
                targets[sym] = 0
                signals[sym] = f"Wait (< {self.lookback + 1} closes)"
                continue

            base_close = hist[-1 - self.lookback].close_price
            cur_close = hist[-1].close_price
            ret_pct = 100.0 * (cur_close / base_close - 1.0)
            if ret_pct > self.threshold_pct:
                targets[sym] = self.target_shares
                signals[sym] = (
                    f"{self.lookback}d ret {ret_pct:+.2f}% > {self.threshold_pct:.2f}% -> Target {self.target_shares}"
                )
            else:
                targets[sym] = 0
                signals[sym] = (
                    f"{self.lookback}d ret {ret_pct:+.2f}% <= {self.threshold_pct:.2f}% -> Target 0"
                )

        return targets, signals
