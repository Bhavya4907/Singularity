"""Strict Week 1 five-day compatibility adapter preserving exact Guide 01 output."""

from __future__ import annotations

from pathlib import Path

from research.backtester.data_handler import load_csv_bars
from research.backtester.engine import BacktestEngine
from research.backtester.execution import ExecutionConfig
from research.backtester.models import BacktestResult
from research.strategies.fixed_day import FixedDayStrategy


WEEK1_EXPECTED_DAYS = 5


def run_week1_backtest(
    csv_path: Path,
    starting_cash: float = 10_000.0,
    buy_day: int = 1,
    sell_day: int = 4,
    shares: int = 4,
    fee_rate: float = 0.001,
    symbol: str = "ASSET",
) -> BacktestResult:
    """Execute the Week 1 five-day fixed rule with strict 5-day Bug E validation."""
    if not (1 <= buy_day < sell_day <= WEEK1_EXPECTED_DAYS):
        raise ValueError(
            f"Invalid Week 1 trade days (buy={buy_day}, sell={sell_day}): "
            f"must satisfy 1 <= buy_day < sell_day <= {WEEK1_EXPECTED_DAYS}"
        )

    bars_by_symbol = load_csv_bars(
        csv_path=csv_path,
        default_symbol=symbol,
        expected_days=WEEK1_EXPECTED_DAYS,
    )
    strategy = FixedDayStrategy(
        symbol=symbol,
        buy_day=buy_day,
        sell_day=sell_day,
        shares=shares,
    )
    engine = BacktestEngine(
        execution_config=ExecutionConfig(
            fee_rate=fee_rate,
            slippage_bps=0.0,
            execution_price="open",
            allow_negative_cash=False,
            allow_short=False,
        )
    )
    return engine.run(bars_by_symbol=bars_by_symbol, strategy=strategy, initial_cash=starting_cash)


def format_week1_lines(result: BacktestResult) -> list[str]:
    """Format a single-symbol BacktestResult into exact Week 1 expected.txt lines."""
    if len(result.symbols) != 1:
        raise ValueError("Week 1 formatter expects a single symbol")
    sym = result.symbols[0]

    fills_by_date: dict[str, tuple[int, float]] = {}
    for fill in result.trades:
        if fill.symbol == sym:
            prev_qty, prev_fee = fills_by_date.get(fill.date_str, (0, 0.0))
            fills_by_date[fill.date_str] = (prev_qty + fill.quantity, prev_fee + fill.fee)

    lines: list[str] = []
    for snap in result.snapshots:
        trade_qty, fee = fills_by_date.get(snap.date_str, (0, 0.0))
        shares = snap.positions[sym]
        cash = 0.0 if abs(snap.cash) < 1e-12 else snap.cash
        equity = 0.0 if abs(snap.equity) < 1e-12 else snap.equity

        sim = snap.stock_returns_pct.get(sym)
        log_ret = snap.stock_log_returns_pct.get(sym)
        if sim is None or log_ret is None:
            returns_str = "NA NA"
        else:
            sim_clean = 0.0 if abs(sim) < 1e-12 else sim
            log_clean = 0.0 if abs(log_ret) < 1e-12 else log_ret
            returns_str = f"{sim_clean:.2f} {log_clean:.2f}"

        lines.append(
            f"{snap.date_str} {trade_qty} {shares} {fee:.2f} {cash:.2f} {equity:.2f} {returns_str}"
        )
    return lines
