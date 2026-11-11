"""Price calculation pipeline.

Pattern: Decorator — the base ``RoomCostComponent`` computes accommodation cost;
each decorator wraps another ``PriceComponent``, delegates to it and then adds
its own contribution (``PriceLine``) to the quote. Decorators can be combined in
any subset/order by ``PriceQuoteBuilder`` (e.g. no bonus decorator for
anonymous users) without subclass explosion.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections import defaultdict

from app.domain.pricing.night_strategies import NightPricingStrategy
from app.domain.pricing.quote import PriceQuote, ServiceCharge, ServiceItem, StayContext
from app.domain.pricing.service_strategies import ServicePricingRegistry
from app.domain.utils import fmt_uah, iter_nights, money, nights_label


class PriceComponent(ABC):
    """Pattern: Decorator — common Component interface."""

    @abstractmethod
    def calculate(self, ctx: StayContext) -> PriceQuote: ...


class RoomCostComponent(PriceComponent):
    """Pattern: Decorator — ConcreteComponent. Uses a night Strategy for every night."""

    def __init__(self, night_strategy: NightPricingStrategy) -> None:
        self.night_strategy = night_strategy

    def calculate(self, ctx: StayContext) -> PriceQuote:
        quote = PriceQuote(nights=ctx.nights)
        charges = [self.night_strategy.price_night(ctx.price_per_night, n) for n in iter_nights(ctx.check_in, ctx.check_out)]
        base_total = money(sum(c.base for c in charges))
        quote.add_line(f"Проживання: {nights_label(ctx.nights)} × {fmt_uah(ctx.price_per_night)}", base_total)
        surcharges: dict[str, list[float]] = defaultdict(list)
        for charge in charges:
            if charge.surcharge and charge.surcharge_label:
                surcharges[charge.surcharge_label].append(charge.surcharge)
        for label, amounts in surcharges.items():
            quote.add_line(f"{label}: {nights_label(len(amounts))}", sum(amounts))
        quote.room_cost = money(sum(c.amount for c in charges))
        return quote


class PriceDecorator(PriceComponent, ABC):
    """Pattern: Decorator — base decorator holding the wrapped component."""

    def __init__(self, inner: PriceComponent) -> None:
        self.inner = inner

    def calculate(self, ctx: StayContext) -> PriceQuote:
        quote = self.inner.calculate(ctx)
        self.apply(quote, ctx)
        return quote

    @abstractmethod
    def apply(self, quote: PriceQuote, ctx: StayContext) -> None: ...


class ServicesDecorator(PriceDecorator):
    """Adds additional services, each priced by its own Strategy."""

    def __init__(self, inner: PriceComponent, items: list[ServiceItem], registry: ServicePricingRegistry) -> None:
        super().__init__(inner)
        self.items = items
        self.registry = registry

    def apply(self, quote: PriceQuote, ctx: StayContext) -> None:
        for item in self.items:
            strategy = self.registry.for_type(item.pricing_type)
            total = strategy.cost(item, ctx.nights, ctx.guests)
            quote.service_charges.append(ServiceCharge(item=item, total=total))
            qty = f" × {item.quantity}" if item.quantity > 1 and item.pricing_type != "per_person_night" else ""
            quote.add_line(f"{item.name} ({fmt_uah(item.unit_price)} {strategy.unit_label}{qty})", total)
            quote.services_cost = money(quote.services_cost + total)


class LongStayDiscountDecorator(PriceDecorator):
    """Applies -X% of the room cost when the stay is long enough."""

    def __init__(self, inner: PriceComponent, min_nights: int, percent: float) -> None:
        super().__init__(inner)
        self.min_nights = min_nights
        self.percent = percent

    def apply(self, quote: PriceQuote, ctx: StayContext) -> None:
        if self.percent <= 0 or ctx.nights < self.min_nights:
            return
        discount = money(quote.room_cost * self.percent / 100)
        quote.discount = money(quote.discount + discount)
        quote.add_line(f"Знижка за тривале проживання (від {nights_label(self.min_nights)}, -{self.percent:g}%)", -discount)


class BonusPaymentDecorator(PriceDecorator):
    """Pays part of the bill with bonus points (1 point = 1 UAH), capped by policy."""

    def __init__(self, inner: PriceComponent, requested: int, available: int, max_percent: float) -> None:
        super().__init__(inner)
        self.requested = max(requested, 0)
        self.available = max(available, 0)
        self.max_percent = max_percent

    def max_payable(self, subtotal: float) -> int:
        return math.floor(subtotal * self.max_percent / 100)

    def apply(self, quote: PriceQuote, ctx: StayContext) -> None:
        used = min(self.requested, self.available, self.max_payable(quote.subtotal))
        if used <= 0:
            return
        quote.bonus_used = used
        quote.add_line("Оплата бонусами", -used)
