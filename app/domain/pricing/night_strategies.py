"""Room night pricing strategies.

Pattern: Strategy — the algorithm that prices a single night is interchangeable
(plain base price vs. weekend markup). ``RoomCostComponent`` depends only on the
``NightPricingStrategy`` abstraction, so new tariffs (seasonal, holidays) can be
added without touching the pricing pipeline (Open/Closed Principle).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from app.domain.policy import HotelPolicy
from app.domain.utils import money


@dataclass(frozen=True, slots=True)
class NightCharge:
    night: date
    base: float
    surcharge: float = 0.0
    surcharge_label: str | None = None

    @property
    def amount(self) -> float:
        return money(self.base + self.surcharge)


class NightPricingStrategy(ABC):
    """Pattern: Strategy — abstract strategy for pricing one night of a stay."""

    @abstractmethod
    def price_night(self, base_price: float, night: date) -> NightCharge: ...


class BaseNightPricing(NightPricingStrategy):
    """Pattern: Strategy — concrete strategy: every night costs the base price."""

    def price_night(self, base_price: float, night: date) -> NightCharge:
        return NightCharge(night=night, base=money(base_price))


class WeekendMarkupPricing(NightPricingStrategy):
    """Pattern: Strategy — concrete strategy: Friday & Saturday nights get a % markup."""

    WEEKEND_DAYS = frozenset({4, 5})  # Friday, Saturday (date.weekday())

    def __init__(self, markup_percent: float) -> None:
        self.markup_percent = markup_percent

    def price_night(self, base_price: float, night: date) -> NightCharge:
        if night.weekday() in self.WEEKEND_DAYS:
            surcharge = money(base_price * self.markup_percent / 100)
            label = f"Надбавка за вихідні (+{self.markup_percent:g}%)"
            return NightCharge(night=night, base=money(base_price), surcharge=surcharge, surcharge_label=label)
        return NightCharge(night=night, base=money(base_price))


def night_strategy_for(policy: HotelPolicy) -> NightPricingStrategy:
    """Choose the strategy that matches the current hotel policy."""
    if policy.weekend_markup_percent > 0:
        return WeekendMarkupPricing(policy.weekend_markup_percent)
    return BaseNightPricing()
