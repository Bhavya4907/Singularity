"""Python Limit Order Book & matching engine using integer price ticks and O(1) cancel."""

from __future__ import annotations

import heapq
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


Side = Literal["B", "S"]
OrderKind = Literal["L", "M"]


@dataclass
class RestingOrder:
    """One active limit order resting in a price-level FIFO queue."""

    order_id: str
    side: Side
    price_ticks: int
    remaining_qty: int
    arrival_seq: int


@dataclass(frozen=True)
class BookEvent:
    """Structured event emitted by matching or cancellation."""

    event_type: Literal["REST", "FILL", "EXPIRE", "CANCEL", "REJECT"]
    order_id: str
    counter_id: str = ""
    side: Side = "B"
    price_ticks: int = 0
    quantity: int = 0

    def format_guide02(self) -> str:
        if self.event_type == "REST":
            return f"REST {self.order_id} {self.price_ticks} {self.quantity}"
        if self.event_type == "FILL":
            return f"FILL {self.order_id} {self.counter_id} {self.price_ticks} {self.quantity}"
        if self.event_type == "EXPIRE":
            return f"EXPIRE {self.order_id} {self.quantity}"
        if self.event_type == "CANCEL":
            return f"CANCEL {self.order_id} {self.quantity}"
        return f"REJECT {self.order_id}"


class OrderBook:
    """Price-time priority Limit Order Book with lazy-heap best price and O(1) ID cancel."""

    def __init__(self) -> None:
        self._bids: dict[int, OrderedDict[str, RestingOrder]] = {}
        self._asks: dict[int, OrderedDict[str, RestingOrder]] = {}
        self._bid_heap: list[int] = []  # negated prices for max-heap
        self._ask_heap: list[int] = []  # positive prices for min-heap
        self._index: dict[str, tuple[Side, int]] = {}
        self._seen_ids: set[str] = set()
        self._next_seq: int = 1
        self.trades: list[dict[str, int | str]] = []

    def _best_bid_price(self) -> int | None:
        while self._bid_heap:
            p = -self._bid_heap[0]
            if p in self._bids and self._bids[p]:
                return p
            heapq.heappop(self._bid_heap)
        return None

    def _best_ask_price(self) -> int | None:
        while self._ask_heap:
            p = self._ask_heap[0]
            if p in self._asks and self._asks[p]:
                return p
            heapq.heappop(self._ask_heap)
        return None

    def best_bid(self) -> int | None:
        return self._best_bid_price()

    def best_ask(self) -> int | None:
        return self._best_ask_price()

    def spread(self) -> int | None:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is None or ba is None:
            return None
        return ba - bb

    def mid_price(self) -> float | None:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is None or ba is None:
            return None
        return 0.5 * (bb + ba)

    def depth_at(self, side: Side, price_ticks: int) -> int:
        levels = self._bids if side == "B" else self._asks
        queue = levels.get(price_ticks)
        if not queue:
            return 0
        return sum(o.remaining_qty for o in queue.values())

    def submit_order(
        self,
        kind: OrderKind,
        order_id: str,
        side: Side,
        price_ticks: int,
        quantity: int,
    ) -> list[BookEvent]:
        if not order_id:
            raise ValueError("Order ID must not be empty")
        if side not in ("B", "S"):
            raise ValueError(f"Invalid side: {side}")
        if quantity <= 0:
            raise ValueError("Order quantity must be positive")
        if kind == "L" and price_ticks <= 0:
            raise ValueError("Limit order price must be positive")
        if kind == "M" and price_ticks != 0:
            raise ValueError("Market order price placeholder must be 0")

        if order_id in self._seen_ids:
            return [BookEvent(event_type="REJECT", order_id=order_id, side=side)]
        self._seen_ids.add(order_id)

        events: list[BookEvent] = []
        remaining = quantity

        while remaining > 0:
            opp_price = self._best_ask_price() if side == "B" else self._best_bid_price()
            if opp_price is None:
                break
            if kind == "L":
                if side == "B" and opp_price > price_ticks:
                    break
                if side == "S" and opp_price < price_ticks:
                    break

            opp_levels = self._asks if side == "B" else self._bids
            queue = opp_levels[opp_price]
            while remaining > 0 and queue:
                resting_id, resting = next(iter(queue.items()))
                fill_qty = min(remaining, resting.remaining_qty)
                remaining -= fill_qty
                resting.remaining_qty -= fill_qty

                events.append(
                    BookEvent(
                        event_type="FILL",
                        order_id=order_id,
                        counter_id=resting_id,
                        side=side,
                        price_ticks=opp_price,
                        quantity=fill_qty,
                    )
                )
                self.trades.append(
                    {
                        "incoming_id": order_id,
                        "resting_id": resting_id,
                        "price_ticks": opp_price,
                        "quantity": fill_qty,
                        "aggressor_side": side,
                    }
                )
                if resting.remaining_qty == 0:
                    queue.popitem(last=False)
                    self._index.pop(resting_id, None)

            if not queue:
                del opp_levels[opp_price]

        if remaining > 0:
            if kind == "L":
                seq = self._next_seq
                self._next_seq += 1
                resting = RestingOrder(order_id, side, price_ticks, remaining, seq)
                own_levels = self._bids if side == "B" else self._asks
                if price_ticks not in own_levels:
                    own_levels[price_ticks] = OrderedDict()
                    if side == "B":
                        heapq.heappush(self._bid_heap, -price_ticks)
                    else:
                        heapq.heappush(self._ask_heap, price_ticks)
                own_levels[price_ticks][order_id] = resting
                self._index[order_id] = (side, price_ticks)
                events.append(
                    BookEvent(
                        event_type="REST",
                        order_id=order_id,
                        side=side,
                        price_ticks=price_ticks,
                        quantity=remaining,
                    )
                )
            else:
                events.append(
                    BookEvent(
                        event_type="EXPIRE",
                        order_id=order_id,
                        side=side,
                        quantity=remaining,
                    )
                )

        return events

    def cancel_order(self, order_id: str) -> list[BookEvent]:
        loc = self._index.pop(order_id, None)
        if loc is None:
            return [BookEvent(event_type="REJECT", order_id=order_id)]

        side, price_ticks = loc
        levels = self._bids if side == "B" else self._asks
        queue = levels[price_ticks]
        removed = queue.pop(order_id)
        if not queue:
            del levels[price_ticks]

        return [
            BookEvent(
                event_type="CANCEL",
                order_id=order_id,
                side=side,
                price_ticks=price_ticks,
                quantity=removed.remaining_qty,
            )
        ]

    def open_orders_in_arrival_order(self) -> list[RestingOrder]:
        orders: list[RestingOrder] = []
        for levels in (self._bids, self._asks):
            for queue in levels.values():
                orders.extend(queue.values())
        orders.sort(key=lambda o: o.arrival_seq)
        return orders

    def snapshot(self) -> dict:
        bb, ba = self.best_bid(), self.best_ask()
        bids = [
            {"price_ticks": p, "total_qty": sum(o.remaining_qty for o in self._bids[p].values()), "order_count": len(self._bids[p])}
            for p in sorted(self._bids.keys(), reverse=True)
        ]
        asks = [
            {"price_ticks": p, "total_qty": sum(o.remaining_qty for o in self._asks[p].values()), "order_count": len(self._asks[p])}
            for p in sorted(self._asks.keys())
        ]
        open_ords = [
            {
                "id": o.order_id,
                "side": o.side,
                "price_ticks": o.price_ticks,
                "remaining_qty": o.remaining_qty,
                "arrival_seq": o.arrival_seq,
            }
            for o in self.open_orders_in_arrival_order()
        ]
        return {
            "best_bid": bb,
            "best_ask": ba,
            "spread": (ba - bb) if (bb is not None and ba is not None) else None,
            "mid_price": (0.5 * (ba + bb)) if (bb is not None and ba is not None) else None,
            "bids": bids,
            "asks": asks,
            "open_orders": open_ords,
        }

    def verify_invariants(self) -> bool:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is not None and ba is not None and bb >= ba:
            return False
        seen_active: set[str] = set()
        for expected_side, levels in (("B", self._bids), ("S", self._asks)):
            for price, queue in levels.items():
                if not queue:
                    return False
                for ord_id, ord_obj in queue.items():
                    if ord_obj.remaining_qty <= 0 or ord_obj.price_ticks != price or ord_obj.side != expected_side:
                        return False
                    if ord_id in seen_active:
                        return False
                    seen_active.add(ord_id)
        return len(seen_active) == len(self._index)


def run_guide02_lines(raw_lines: list[str]) -> tuple[list[str], dict]:
    """Execute Guide 02 text lines and return (output_lines, final_snapshot)."""
    book = OrderBook()
    output: list[str] = []

    for line_no, raw in enumerate(raw_lines, start=1):
        stripped = raw.strip()
        if not stripped:
            continue
        tokens = stripped.split()
        kind = tokens[0]

        if kind in ("L", "M"):
            if len(tokens) != 5:
                raise ValueError(f"Bad row on line {line_no}: {raw!r}")
            order_id = tokens[1]
            side = tokens[2]
            if side not in ("B", "S"):
                raise ValueError(f"Bad row on line {line_no}: invalid side {side!r}")
            try:
                price = int(tokens[3])
                qty = int(tokens[4])
            except ValueError as exc:
                raise ValueError(f"Bad row on line {line_no}: non-integer price/qty") from exc
            events = book.submit_order(kind, order_id, side, price, qty)  # type: ignore[arg-type]
        elif kind == "X":
            if len(tokens) != 2:
                raise ValueError(f"Bad row on line {line_no}: {raw!r}")
            events = book.cancel_order(tokens[1])
        else:
            raise ValueError(f"Bad row on line {line_no}: {raw!r}")

        assert book.verify_invariants(), "OrderBook invariant violation"
        for ev in events:
            output.append(ev.format_guide02())

    for ord_obj in book.open_orders_in_arrival_order():
        output.append(
            f"OPEN {ord_obj.order_id} {ord_obj.side} {ord_obj.price_ticks} {ord_obj.remaining_qty}"
        )
    return output, book.snapshot()


def run_guide02_file(orders_path: Path) -> list[str]:
    """Read orders.txt and return Guide 02 formatted output lines."""
    if not orders_path.is_file():
        raise FileNotFoundError("Missing orders.txt")
    raw_lines = orders_path.read_text(encoding="utf-8-sig").splitlines()
    output, _ = run_guide02_lines(raw_lines)
    return output
