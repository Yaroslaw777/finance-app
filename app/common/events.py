"""Шина подій (патерн Observer, ЛР2 п. 3.3).

TransactionModule публікує подію, а BudgetModule та AuditLogModule на неї
підписуються. Завдяки цьому TransactionService не залежить від них напряму.
"""
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class TransactionChangedEvent:
    user_id: int
    action: str            # created | updated | deleted
    tx_id: int
    tx_type: str           # income | expense
    category_id: int
    amount: Decimal
    date: str


class EventPublisher:
    """Проста синхронна шина: кожен підписник реалізує IEventListener."""

    def __init__(self):
        self._listeners = []

    def subscribe(self, listener):
        self._listeners.append(listener)

    def publish(self, event):
        for listener in self._listeners:
            listener.on_transaction_changed(event)
