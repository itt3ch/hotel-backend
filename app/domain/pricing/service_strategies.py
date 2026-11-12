"""Additional-service pricing strategies (one per ``pricing_type``).

Pattern: Strategy — each ``pricing_type`` (per_stay / per_night /
per_person_night) is a separate algorithm object; ``ServicesDecorator`` asks the
``ServicePricingRegistry`` for the right one instead of using if/elif chains.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.exceptions import ValidationFailed
from app.domain.pricing.quote import ServiceItem
from app.domain.utils import money
from app.domain.enums import PricingType


class ServicePricingStrategy(ABC):
    """Pattern: Strategy — abstract strategy computing the cost of one service."""

    unit_label: str = ""

    @abstractmethod
    def cost(self, item: ServiceItem, nights: int, guests: int) -> float: ...


class PerStayPricing(ServicePricingStrategy):
    unit_label = "за перебування"

    def cost(self, item: ServiceItem, nights: int, guests: int) -> float:
        return money(item.unit_price * item.quantity)


class PerNightPricing(ServicePricingStrategy):
    unit_label = "за ніч"

    def cost(self, item: ServiceItem, nights: int, guests: int) -> float:
        return money(item.unit_price * item.quantity * nights)


class PerPersonNightPricing(ServicePricingStrategy):
    """Quantity is ignored: the price is multiplied by guests and nights."""

    unit_label = "за особу/ніч"

    def cost(self, item: ServiceItem, nights: int, guests: int) -> float:
        return money(item.unit_price * guests * nights)


class ServicePricingRegistry:
    """Maps ``pricing_type`` -> strategy (lookup table instead of conditionals)."""

    def __init__(self, strategies: dict[str, ServicePricingStrategy] | None = None) -> None:
        self._strategies = strategies or {
            PricingType.PER_STAY.value: PerStayPricing(),
            PricingType.PER_NIGHT.value: PerNightPricing(),
            PricingType.PER_PERSON_NIGHT.value: PerPersonNightPricing(),
        }

    def register(self, pricing_type: str, strategy: ServicePricingStrategy) -> None:
        self._strategies[pricing_type] = strategy

    def for_type(self, pricing_type: str) -> ServicePricingStrategy:
        try:
            return self._strategies[pricing_type]
        except KeyError as exc:
            raise ValidationFailed(f"Невідомий тип тарифікації послуги: {pricing_type}") from exc
