"""Causal N-day Simple Moving Average threshold strategy (generalized Rule B)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from research.backtester.models import Bar
from research.strategies.base import Strategy


class SmaThresholdStrategy(Strategy):
    """
    Hold target_shares when today's close exceeds the trailing N-day close SMA.

    Supports single or multiple symbols with strictly causal lookback.
    """

    def __init__(
        self,
        symbols: list[str] | None = None,
        window: int = 3,
        target_shares: int = 5,
    ) -> None:
        if window < 1:
            raise ValueError("SMA window must be >= 1")
        if target_shares <= 0:
            raise ValueError("target_shares must be positive")
        self.symbols = symbols
        self.window = window
        self.target_shares = target_shares

    @property
    def name(self) -> str:
        return f"sma_threshold_{self.window}d"

    def declare_config(self) -> dict[str, Any]:
        return {
            "symbols": self.symbols,
            "window": self.window,
            "target_shares": self.target_shares,
        }

    def required_lookback(self) -> int:
        return self.window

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
            if len(hist) < self.window:
                targets[sym] = 0
                signals[sym] = f"Wait (< {self.window} closes)"
                continue

            sma = sum(bar.close_price for bar in hist[-self.window :]) / self.window
            last_close = hist[-1].close_price
            if last_close > sma:
                targets[sym] = self.target_shares
                signals[sym] = (
                    f"Close {last_close:.2f} > {self.window}d SMA {sma:.2f} -> Target {self.target_shares}"
                )
            else:
                targets[sym] = 0
                signals[sym] = f"Close {last_close:.2f} <= {self.window}d SMA {sma:.2f} -> Target 0"

        return targets, signals
