"""Builder for price quotes.

Pattern: Builder — the quote depends on many optional parts (services, bonus,
long-stay discount). ``PriceQuoteBuilder`` collects them step by step with a
fluent interface and in ``build()`` assembles the Decorator chain on top of the
Strategy-based base component, so clients never wire decorators by hand.
"""
from __future__ import annotations

import math
from datetime import date

from app.domain.policy import HotelPolicy
from app.domain.pricing.components import (
    BonusPaymentDecorator,
    LongStayDiscountDecorator,
    PriceComponent,
    RoomCostComponent,
    ServicesDecorator,
)
from app.domain.pricing.night_strategies import NightPricingStrategy, night_strategy_for
from app.domain.pricing.quote import PriceQuote, ServiceItem, StayContext
from app.domain.pricing.service_strategies import ServicePricingRegistry


class PriceQuoteBuilder:
    """Pattern: Builder — step-by-step construction of a ``PriceQuote``."""

    def __init__(
        self,
        policy: HotelPolicy,
        night_strategy: NightPricingStrategy | None = None,
        service_registry: ServicePricingRegistry | None = None,
    ) -> None:
        self.policy = policy
        self.night_strategy = night_strategy or night_strategy_for(policy)
        self.service_registry = service_registry or ServicePricingRegistry()
        self._check_in: date | None = None
        self._check_out: date | None = None
        self._guests = 1
        self._price_per_night: float | None = None
        self._services: list[ServiceItem] = []
        self._bonus_requested = 0
        self._bonus_available = 0

    def for_stay(self, check_in: date, check_out: date, guests: int) -> "PriceQuoteBuilder":
        self._check_in, self._check_out, self._guests = check_in, check_out, guests
        return self

    def with_room_price(self, price_per_night: float) -> "PriceQuoteBuilder":
        self._price_per_night = price_per_night
        return self

    def add_service(self, item: ServiceItem) -> "PriceQuoteBuilder":
        self._services.append(item)
        return self

    def with_services(self, items: list[ServiceItem]) -> "PriceQuoteBuilder":
        for item in items:
            self.add_service(item)
        return self

    def pay_with_bonus(self, requested: int, available: int) -> "PriceQuoteBuilder":
        self._bonus_requested, self._bonus_available = requested, available
        return self

    def build_pipeline(self) -> PriceComponent:
        component: PriceComponent = RoomCostComponent(self.night_strategy)
        if self._services:
            component = ServicesDecorator(component, list(self._services), self.service_registry)
        if self.policy.long_stay_discount_percent > 0:
            component = LongStayDiscountDecorator(
                component, self.policy.long_stay_min_nights, self.policy.long_stay_discount_percent
            )
        if self._bonus_requested > 0 and self._bonus_available > 0:
            component = BonusPaymentDecorator(
                component, self._bonus_requested, self._bonus_available, self.policy.max_bonus_payment_percent
            )
        return component

    def build(self) -> PriceQuote:
        if self._check_in is None or self._check_out is None or self._price_per_night is None:
            raise ValueError("Stay dates and room price are required to build a quote")
        ctx = StayContext(self._check_in, self._check_out, self._guests, self._price_per_night)
        quote = self.build_pipeline().calculate(ctx)
        quote.bonus_to_earn = math.floor(quote.total * self.policy.bonus_earn_percent / 100)
        return quote
