"""Portfolio accounting: cash, positions, trade ledger, and daily valuation."""

from __future__ import annotations

import math

from research.backtester.models import Bar, Fill, PortfolioSnapshot


class Portfolio:
    """Tracks cash, multi-symbol share holdings, fills, and daily mark-to-market snapshots."""

    def __init__(self, initial_cash: float, symbols: list[str]) -> None:
        if not (math.isfinite(initial_cash) and initial_cash > 0.0):
            raise ValueError("Initial cash must be finite and positive")
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.positions: dict[str, int] = {sym: 0 for sym in symbols}
        self.trades: list[Fill] = []
        self.snapshots: list[PortfolioSnapshot] = []
        self._previous_equity: float | None = None
        self._previous_closes: dict[str, float] = {}

    def apply_fill(self, fill: Fill) -> None:
        """Apply a validated Fill to cash and share holdings."""
        self.cash -= fill.quantity * fill.fill_price + fill.fee
        if abs(self.cash) < 1e-12:
            self.cash = 0.0
        self.positions[fill.symbol] = self.positions.get(fill.symbol, 0) + fill.quantity
        self.trades.append(fill)

    def mark_to_market(
        self,
        date_str: str,
        close_bars: dict[str, Bar],
        signals: dict[str, str] | None = None,
    ) -> PortfolioSnapshot:
        """Value all positions at today's close and record a daily snapshot."""
        market_values: dict[str, float] = {}
        equity = self.cash
        stock_returns: dict[str, float | None] = {}
        stock_log_returns: dict[str, float | None] = {}

        for sym, bar in close_bars.items():
            qty = self.positions.get(sym, 0)
            mv = qty * bar.close_price
            market_values[sym] = mv
            equity += mv

            prev_close = self._previous_closes.get(sym)
            if prev_close is None:
                stock_returns[sym] = None
                stock_log_returns[sym] = None
            else:
                ratio = bar.close_price / prev_close
                stock_returns[sym] = 100.0 * (ratio - 1.0)
                stock_log_returns[sym] = 100.0 * math.log(ratio)
            self._previous_closes[sym] = bar.close_price

        daily_ret: float | None = None
        log_ret: float | None = None
        if self._previous_equity is not None and self._previous_equity > 0.0:
            eq_ratio = equity / self._previous_equity
            daily_ret = 100.0 * (eq_ratio - 1.0)
            log_ret = 100.0 * math.log(eq_ratio)
        self._previous_equity = equity

        snapshot = PortfolioSnapshot(
            date_str=date_str,
            cash=self.cash,
            positions=dict(self.positions),
            market_values=market_values,
            equity=equity,
            daily_return_pct=daily_ret,
            log_return_pct=log_ret,
            stock_returns_pct=stock_returns,
            stock_log_returns_pct=stock_log_returns,
            signals=dict(signals or {}),
        )
        self.snapshots.append(snapshot)
        return snapshot
