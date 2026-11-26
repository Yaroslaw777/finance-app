"""Робота з грошима без float (SyRS-008, Accuracy-001).

У БД суми зберігаються цілими числами в мінімальних одиницях (копійки),
у сервісах використовується Decimal з точністю до 0,01 UAH.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from .errors import ValidationError

CENT = Decimal("0.01")


def parse_amount(value, *, allow_zero=False):
    """Перетворює вхідне значення на Decimal та перевіряє правила FR-009."""
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValidationError("Сума має бути числом")
    if not amount.is_finite():
        raise ValidationError("Сума має бути скінченним числом")
    if amount != amount.quantize(CENT, rounding=ROUND_HALF_UP):
        raise ValidationError("Сума може мати не більше двох знаків після коми")
    if amount < 0 or (amount == 0 and not allow_zero):
        raise ValidationError("Сума має бути більшою за нуль")
    return amount.quantize(CENT)


def to_minor(amount):
    """Decimal -> int (копійки) для збереження в БД."""
    return int((Decimal(amount) / CENT).to_integral_value(ROUND_HALF_UP))


def from_minor(minor):
    """int (копійки) -> Decimal для бізнес-логіки."""
    return (Decimal(minor) * CENT).quantize(CENT)


def fmt(amount):
    """Рядкове подання для JSON/CSV (завжди два знаки)."""
    return f"{Decimal(amount).quantize(CENT):.2f}"
