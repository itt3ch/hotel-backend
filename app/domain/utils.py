"""Small pure helpers used across the domain layer."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal


def money(value: float) -> float:
    """Round a monetary amount to kopecks (half-up, not banker's rounding)."""
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def iter_nights(check_in: date, check_out: date):
    """Yield the date of every night of a stay (check_out is exclusive)."""
    current = check_in
    while current < check_out:
        yield current
        current += timedelta(days=1)


def plural_uk(n: int, one: str, few: str, many: str) -> str:
    """Ukrainian plural form: 1 ніч, 2 ночі, 5 ночей."""
    n_abs = abs(n)
    if n_abs % 10 == 1 and n_abs % 100 != 11:
        return one
    if 2 <= n_abs % 10 <= 4 and not 12 <= n_abs % 100 <= 14:
        return few
    return many


def nights_label(n: int) -> str:
    return f"{n} {plural_uk(n, 'ніч', 'ночі', 'ночей')}"


def fmt_uah(value: float) -> str:
    text = f"{value:,.2f}".replace(",", " ")
    if text.endswith(".00"):
        text = text[:-3]
    return f"{text} грн"


UA_MONTHS = [
    "Січень", "Лютий", "Березень", "Квітень", "Травень", "Червень",
    "Липень", "Серпень", "Вересень", "Жовтень", "Листопад", "Грудень",
]
