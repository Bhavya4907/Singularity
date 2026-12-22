"""Trade execution, transaction costs, and slippage simulation."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from research.backtester.models import Bar, Fill, Order


@dataclass(frozen=True)
class ExecutionConfig:
    """Configurable fill price, commission, slippage, and capital constraints."""

    fee_rate: float = 0.001
    slippage_bps: float = 0.0
    execution_price: str = "open"
    allow_negative_cash: bool = False
    allow_short: bool = False

    def validate(self) -> None:
        if not (math.isfinite(self.fee_rate) and self.fee_rate >= 0.0):
            raise ValueError("Fee rate must be finite and non-negative")
        if not (math.isfinite(self.slippage_bps) and self.slippage_bps >= 0.0):
            raise ValueError("Slippage bps must be finite and non-negative")
        if self.execution_price not in ("open", "close"):
            raise ValueError("execution_price must be 'open' or 'close'")

    def to_dict(self) -> dict:
        return asdict(self)


class ExecutionModel:
    """Simulates deterministic order fills with configurable fee and slippage."""

    def __init__(self, config: ExecutionConfig | None = None) -> None:
        self.config = config or ExecutionConfig()
        self.config.validate()

    def execute(
        self,
        order: Order,
        bar: Bar,
        available_cash: float,
        current_shares: int,
    ) -> Fill | None:
        """Convert an order into a validated Fill on the provided bar."""
        if order.quantity == 0:
            return None

        ref_price = bar.open_price if self.config.execution_price == "open" else bar.close_price
        slip_mult = self.config.slippage_bps / 10_000.0
        if order.quantity > 0:
            fill_price = ref_price * (1.0 + slip_mult)
        else:
            fill_price = ref_price * (1.0 - slip_mult)

        slippage_cost = abs(order.quantity) * abs(fill_price - ref_price)
        fee = abs(order.quantity) * fill_price * self.config.fee_rate
        cash_delta = order.quantity * fill_price + fee

        if not self.config.allow_negative_cash and order.quantity > 0:
            if available_cash - cash_delta < -1e-9:
                raise ValueError(
                    f"Insufficient cash on {bar.date_str}: need {cash_delta:.2f}, have {available_cash:.2f}"
                )

        if not self.config.allow_short and current_shares + order.quantity < 0:
            raise ValueError(
                f"Cannot sell {-order.quantity} shares of {order.symbol} on {bar.date_str}: "
                f"only hold {current_shares}"
            )

        return Fill(
            date_str=bar.date_str,
            symbol=order.symbol,
            quantity=order.quantity,
            reference_price=ref_price,
            fill_price=fill_price,
            fee=fee,
            slippage_cost=slippage_cost,
        )
