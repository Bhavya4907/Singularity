"""Abstract base Strategy contract enforcing causal history isolation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from typing import Any

from research.backtester.models import Bar


class Strategy(ABC):
    """Base interface that every Singularity trading strategy must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable identifier of the strategy."""

    @abstractmethod
    def declare_config(self) -> dict[str, Any]:
        """Return explicit strategy inputs and parameter configuration."""

    def required_lookback(self) -> int:
        """Minimum closed bars needed before generating active signals."""
        return 1

    def on_open_schedule(
        self,
        day_index: int,
        date_str: str,
        open_bars: Mapping[str, Bar],
        current_positions: Mapping[str, int],
    ) -> dict[str, int] | None:
        """
        Optional hook for pre-scheduled rules fixed prior to Day 1 (e.g., Fixed-Day Rule A).

        Return None when the strategy decides solely at close via on_close().
        """
        return None

    def on_close(
        self,
        day_index: int,
        visible_history: Mapping[str, Sequence[Bar]],
        current_positions: Mapping[str, int],
    ) -> tuple[dict[str, int], dict[str, str]]:
        """
        Decide target share holdings for the NEXT trading day's open.

        visible_history contains ONLY bars up to and including day_index.
        Returns (target_positions_by_symbol, signal_notes_by_symbol).
        """
        return dict(current_positions), {sym: "Hold / Flat" for sym in visible_history}
