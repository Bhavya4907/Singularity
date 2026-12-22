"""Portfolio performance, drawdown, risk, and trade analytics."""

from __future__ import annotations

import math
from typing import Any

from research.backtester.models import Bar, Fill, PortfolioSnapshot


TRADING_DAYS_PER_YEAR = 252.0


def _compute_round_trip_stats(trades: list[Fill]) -> tuple[int, float]:
    """Compute completed sell trade count and win rate using average cost basis."""
    avg_cost: dict[str, float] = {}
    held_qty: dict[str, int] = {}
    wins = 0
    closed_trades = 0

    for fill in trades:
        sym = fill.symbol
        cur_qty = held_qty.get(sym, 0)
        cur_cost = avg_cost.get(sym, 0.0)

        if fill.quantity > 0:
            total_cost = cur_qty * cur_cost + fill.quantity * fill.fill_price + fill.fee
            new_qty = cur_qty + fill.quantity
            held_qty[sym] = new_qty
            avg_cost[sym] = total_cost / new_qty if new_qty > 0 else 0.0
        elif fill.quantity < 0:
            sold = -fill.quantity
            entry_basis = sold * cur_cost
            proceeds_net = sold * fill.fill_price - fill.fee
            realized_pnl = proceeds_net - entry_basis
            closed_trades += 1
            if realized_pnl > 0.0:
                wins += 1
            remaining = cur_qty - sold
            held_qty[sym] = remaining
            if remaining <= 0:
                avg_cost[sym] = 0.0

    win_rate = (100.0 * wins / closed_trades) if closed_trades > 0 else 0.0
    return closed_trades, win_rate


def compute_performance_metrics(
    initial_cash: float,
    snapshots: list[PortfolioSnapshot],
    trades: list[Fill],
    bars_by_symbol: dict[str, list[Bar]],
) -> dict[str, Any]:
    """Compute return, risk, drawdown, trade, cost, and summary metrics."""
    if not snapshots:
        raise ValueError("Cannot compute metrics on empty snapshots")

    equities = [initial_cash] + [snap.equity for snap in snapshots]
    peak = equities[0]
    max_dd_abs = 0.0
    max_dd_pct = 0.0
    for eq in equities[1:]:
        if eq > peak:
            peak = eq
        drop = peak - eq
        drop_pct = (100.0 * drop / peak) if peak > 0 else 0.0
        if drop_pct > max_dd_pct:
            max_dd_pct = drop_pct
            max_dd_abs = drop

    final_equity = snapshots[-1].equity
    net_profit = final_equity - initial_cash
    total_return_frac = final_equity / initial_cash - 1.0
    total_return_pct = 100.0 * total_return_frac

    # Daily equity returns (from starting cash through each close)
    daily_frac_returns = [
        (equities[i] / equities[i - 1] - 1.0)
        for i in range(1, len(equities))
        if equities[i - 1] > 0
    ]
    n_periods = len(daily_frac_returns)
    annualized_return_pct = (
        100.0 * ((1.0 + total_return_frac) ** (TRADING_DAYS_PER_YEAR / n_periods) - 1.0)
        if n_periods >= 2 and (1.0 + total_return_frac) > 0
        else 0.0
    )

    if len(daily_frac_returns) >= 2:
        mean_r = sum(daily_frac_returns) / len(daily_frac_returns)
        var_r = sum((r - mean_r) ** 2 for r in daily_frac_returns) / (len(daily_frac_returns) - 1)
        daily_vol = math.sqrt(var_r)
        ann_vol_pct = daily_vol * math.sqrt(TRADING_DAYS_PER_YEAR) * 100.0
        sharpe = ((mean_r * TRADING_DAYS_PER_YEAR) / (daily_vol * math.sqrt(TRADING_DAYS_PER_YEAR))) if daily_vol > 0 else 0.0
    else:
        ann_vol_pct = 0.0
        sharpe = 0.0

    total_fees = sum(t.fee for t in trades)
    total_slippage = sum(t.slippage_cost for t in trades)
    traded_notional = sum(abs(t.quantity) * t.fill_price for t in trades)
    avg_equity = sum(snap.equity for snap in snapshots) / len(snapshots)
    turnover = (traded_notional / avg_equity) if avg_equity > 0 else 0.0
    closed_trades, win_rate_pct = _compute_round_trip_stats(trades)

    primary_sym = sorted(bars_by_symbol.keys())[0]
    primary_bars = bars_by_symbol[primary_sym]
    stock_return_pct = 100.0 * (primary_bars[-1].close_price / primary_bars[0].open_price - 1.0)
    stock_close_to_close_pct = 100.0 * (primary_bars[-1].close_price / primary_bars[0].close_price - 1.0)

    stock_moves = [
        (abs(snap.stock_returns_pct[primary_sym]), snap.stock_returns_pct[primary_sym], snap.date_str)
        for snap in snapshots
        if snap.stock_returns_pct.get(primary_sym) is not None
    ]
    biggest_stock = max(stock_moves, key=lambda x: x[0]) if stock_moves else (0.0, 0.0, snapshots[0].date_str)

    trades_by_date: dict[str, int] = {}
    for t in trades:
        if t.symbol == primary_sym:
            trades_by_date[t.date_str] = trades_by_date.get(t.date_str, 0) + t.quantity

    account_moves = []
    for idx, snap in enumerate(snapshots):
        prev_eq = initial_cash if idx == 0 else snapshots[idx - 1].equity
        delta = snap.equity - prev_eq
        pct = 100.0 * (snap.equity / prev_eq - 1.0) if prev_eq > 0 else 0.0
        account_moves.append((abs(delta), delta, pct, snap.date_str, trades_by_date.get(snap.date_str, 0)))
    biggest_acct = max(account_moves, key=lambda x: x[0])

    return {
        "final_equity": round(final_equity, 2),
        "net_profit": round(net_profit, 2),
        "total_return_pct": round(total_return_pct, 2),
        "annualized_return_pct": round(annualized_return_pct, 2),
        "annualized_volatility_pct": round(ann_vol_pct, 2),
        "sharpe_ratio": round(sharpe, 4),
        "max_drawdown_abs": round(max_dd_abs, 2),
        "max_drawdown_pct": round(max_dd_pct, 2),
        "win_rate_pct": round(win_rate_pct, 2),
        "num_round_trips": closed_trades,
        "num_trades": len(trades),
        "turnover": round(turnover, 4),
        "total_fees": round(total_fees, 2),
        "total_slippage": round(total_slippage, 2),
        "stock_return_pct": round(stock_close_to_close_pct, 2),
        "stock_open_to_close_pct": round(stock_return_pct, 2),
        "biggest_stock_move": {
            "date": biggest_stock[2],
            "pct": round(biggest_stock[1], 2),
        },
        "biggest_account_change": {
            "date": biggest_acct[3],
            "delta": round(biggest_acct[1], 2),
            "pct": round(biggest_acct[2], 2),
            "trade": biggest_acct[4],
        },
    }
