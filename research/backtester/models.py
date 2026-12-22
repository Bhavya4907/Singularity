"""Core immutable and ledger data models for the Singularity backtester."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass(frozen=True)
class Bar:
    """One trading bar for a single symbol."""

    date_str: str
    parsed_date: date
    symbol: str
    open_price: float
    high_price: float
    low_price: float
    close_price: float
    volume: int | None = None


@dataclass(frozen=True)
class Order:
    """Signed order generated to move from current position to target shares."""

    symbol: str
    quantity: int
    reason: str = ""


@dataclass(frozen=True)
class Fill:
    """Executed trade fill with price, fee, and slippage."""

    date_str: str
    symbol: str
    quantity: int
    reference_price: float
    fill_price: float
    fee: float
    slippage_cost: float


@dataclass(frozen=True)
class PortfolioSnapshot:
    """End-of-day account state and returns."""

    date_str: str
    cash: float
    positions: dict[str, int]
    market_values: dict[str, float]
    equity: float
    daily_return_pct: float | None
    log_return_pct: float | None
    stock_returns_pct: dict[str, float | None] = field(default_factory=dict)
    stock_log_returns_pct: dict[str, float | None] = field(default_factory=dict)
    signals: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class BacktestResult:
    """Complete reproducible output of a backtest run."""

    strategy_name: str
    strategy_config: dict[str, Any]
    execution_config: dict[str, Any]
    symbols: list[str]
    dates: list[str]
    initial_cash: float
    snapshots: list[PortfolioSnapshot]
    trades: list[Fill]
    metrics: dict[str, Any]
    bars_by_symbol: dict[str, list[Bar]]
