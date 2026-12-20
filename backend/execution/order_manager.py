"""Order lifecycle manager: NEW -> PARTIAL_FILL -> FILLED / CANCELED / REJECTED."""

from dataclasses import dataclass, field
from typing import Dict


@dataclass
class Order:
    order_id: str
    symbol: str
    side: str
    qty: float
    status: str = "NEW"
    filled_qty: float = 0.0
    reason: str = ""


class OrderManager:
    def __init__(self) -> None:
        self.orders: Dict[str, Order] = {}

    def submit(self, order_id: str, symbol: str, side: str, qty: float) -> Order:
        order = Order(order_id=order_id, symbol=symbol, side=side, qty=qty, status="NEW")
        self.orders[order_id] = order
        return order

    def mark_partial(self, order_id: str, filled_qty: float) -> None:
        if order_id in self.orders:
            self.orders[order_id].status = "PARTIAL_FILL"
            self.orders[order_id].filled_qty = filled_qty

    def mark_filled(self, order_id: str) -> None:
        if order_id in self.orders:
            self.orders[order_id].status = "FILLED"
            self.orders[order_id].filled_qty = self.orders[order_id].qty

    def mark_rejected(self, order_id: str, reason: str) -> None:
        if order_id in self.orders:
            self.orders[order_id].status = "REJECTED"
            self.orders[order_id].reason = reason

    def cancel(self, order_id: str) -> None:
        if order_id in self.orders:
            self.orders[order_id].status = "CANCELED"
