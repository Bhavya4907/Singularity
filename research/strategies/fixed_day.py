"""Fixed-day buy/sell schedule strategy (Week 1 Rule A backward compatibility)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from research.backtester.models import Bar
from research.strategies.base import Strategy


class FixedDayStrategy(Strategy):
    """Pre-scheduled fixed-day entry and exit rule generalized to arbitrary dataset lengths."""

    def __init__(
        self,
        symbol: str = "ASSET",
        buy_day: int = 1,
        sell_day: int = 4,
        shares: int = 4,
    ) -> None:
        if shares <= 0:
            raise ValueError("Shares must be positive")
        if buy_day < 1 or buy_day >= sell_day:
            raise ValueError(f"Invalid trade days (buy={buy_day}, sell={sell_day}): require 1 <= buy_day < sell_day")
        self.symbol = symbol
        self.buy_day = buy_day
        self.sell_day = sell_day
        self.shares = shares

    @property
    def name(self) -> str:
        return "fixed_day"

    def declare_config(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "buy_day": self.buy_day,
            "sell_day": self.sell_day,
            "shares": self.shares,
        }

    def on_open_schedule(
        self,
        day_index: int,
        date_str: str,
        open_bars: Mapping[str, Bar],
        current_positions: Mapping[str, int],
    ) -> dict[str, int] | None:
        one_based_day = day_index + 1
        if one_based_day == self.buy_day:
            return {self.symbol: self.shares}
        if one_based_day == self.sell_day:
            return {self.symbol: 0}
        return None
