"""Business policy value object (snapshot of administrator settings)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HotelPolicy:
    bonus_earn_percent: float = 5
    max_bonus_payment_percent: float = 30
    long_stay_min_nights: int = 7
    long_stay_discount_percent: float = 10
    weekend_markup_percent: float = 15
    free_cancellation_hours: int = 24

    @classmethod
    def from_object(cls, obj: object) -> "HotelPolicy":
        return cls(**{name: getattr(obj, name) for name in cls.__dataclass_fields__})
