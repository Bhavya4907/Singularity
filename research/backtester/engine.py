"""Causal multi-symbol event-driven backtesting engine."""

from __future__ import annotations

from research.backtester.data_handler import align_bars_by_date
from research.backtester.execution import ExecutionConfig, ExecutionModel
from research.backtester.models import BacktestResult, Bar, Order
from research.performance.metrics import compute_performance_metrics
from research.portfolio.accounting import Portfolio
from research.strategies.base import Strategy


class BacktestEngine:
    """Replays bars strictly in chronological order without look-ahead bias."""

    def __init__(self, execution_config: ExecutionConfig | None = None) -> None:
        self.execution_config = execution_config or ExecutionConfig()
        self.execution_model = ExecutionModel(self.execution_config)

    def run(
        self,
        bars_by_symbol: dict[str, list[Bar]],
        strategy: Strategy,
        initial_cash: float = 10_000.0,
    ) -> BacktestResult:
        """Run a strategy across aligned historical bars and return full ledger and metrics."""
        dates, aligned = align_bars_by_date(bars_by_symbol)
        symbols = sorted(aligned.keys())
        portfolio = Portfolio(initial_cash=initial_cash, symbols=symbols)

        pending_targets: dict[str, int] | None = None

        for t, date_str in enumerate(dates):
            open_bars = {sym: aligned[sym][t] for sym in symbols}

            # Pre-scheduled calendar rules (e.g., FixedDayStrategy) take precedence at open;
            # signal-based strategies use targets queued at t-1 close.
            scheduled = strategy.on_open_schedule(t, date_str, open_bars, dict(portfolio.positions))
            active_targets = scheduled if scheduled is not None else pending_targets

            day_trade_notes: dict[str, str] = {}
            if active_targets is not None:
                orders: list[Order] = []
                for sym in symbols:
                    target_qty = active_targets.get(sym, portfolio.positions.get(sym, 0))
                    delta = target_qty - portfolio.positions.get(sym, 0)
                    if delta != 0:
                        orders.append(Order(symbol=sym, quantity=delta))

                # Process sells before buys so sale proceeds fund subsequent buys deterministically.
                orders.sort(key=lambda o: (0 if o.quantity < 0 else 1, o.symbol))
                for order in orders:
                    bar = open_bars[order.symbol]
                    cur_qty = portfolio.positions.get(order.symbol, 0)
                    fill = self.execution_model.execute(order, bar, portfolio.cash, cur_qty)
                    if fill is not None:
                        portfolio.apply_fill(fill)
                        if scheduled is not None:
                            action = "Buy" if fill.quantity > 0 else "Sell"
                            day_trade_notes[order.symbol] = (
                                f"{action} {abs(fill.quantity)} @ {self.execution_config.execution_price} {fill.fill_price:.2f}"
                            )

            pending_targets = None

            # At close t: isolate strictly causal history [0 .. t] before asking for tomorrow's targets.
            visible_history = {sym: tuple(aligned[sym][: t + 1]) for sym in symbols}
            next_targets, close_signals = strategy.on_close(t, visible_history, dict(portfolio.positions))
            pending_targets = next_targets

            merged_signals = dict(close_signals)
            if scheduled is not None or day_trade_notes:
                for sym in symbols:
                    if sym in day_trade_notes:
                        merged_signals[sym] = day_trade_notes[sym]
                    elif merged_signals.get(sym) == "Hold / Flat":
                        merged_signals[sym] = "Hold / Flat"

            portfolio.mark_to_market(date_str=date_str, close_bars=open_bars, signals=merged_signals)

        metrics = compute_performance_metrics(
            initial_cash=initial_cash,
            snapshots=portfolio.snapshots,
            trades=portfolio.trades,
            bars_by_symbol=aligned,
        )

        return BacktestResult(
            strategy_name=strategy.name,
            strategy_config=strategy.declare_config(),
            execution_config=self.execution_config.to_dict(),
            symbols=symbols,
            dates=dates,
            initial_cash=initial_cash,
            snapshots=portfolio.snapshots,
            trades=portfolio.trades,
            metrics=metrics,
            bars_by_symbol=aligned,
        )
