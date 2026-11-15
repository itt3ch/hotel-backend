"""Assembling a booking from a request.

Pattern: Builder — ``BookingBuilder`` gathers the parts of a booking (guest,
room, dates, guests, services, bonus payment) through a fluent interface and
produces either a ``PriceQuote`` (``quote()``) or a fully populated
``Booking`` aggregate with its ``BookingService`` lines (``build()``).
It delegates price computation to ``PriceQuoteBuilder`` (Strategy + Decorator).
GRASP Creator: the builder has all the data needed to create ``Booking`` and
``BookingService`` instances, so it is the one that creates them.
"""
from __future__ import annotations

from datetime import date

from app.domain.enums import BookingStatus
from app.domain.policy import HotelPolicy
from app.domain.pricing import PriceQuote, PriceQuoteBuilder, ServiceItem
from app.domain.pricing.service_strategies import ServicePricingRegistry
from app.models import Booking, BookingService, Room, Service, User


class BookingBuilder:
    """Pattern: Builder — step-by-step creation of a ``Booking``."""

    def __init__(self, policy: HotelPolicy, service_registry: ServicePricingRegistry | None = None) -> None:
        self.policy = policy
        self.service_registry = service_registry or ServicePricingRegistry()
        self._user: User | None = None
        self._room: Room | None = None
        self._check_in: date | None = None
        self._check_out: date | None = None
        self._guests = 1
        self._services: list[ServiceItem] = []
        self._bonus_requested = 0
        self._bonus_available = 0
        self._quote: PriceQuote | None = None

    # ---- fluent steps -------------------------------------------------
    def for_user(self, user: User | None) -> "BookingBuilder":
        self._user = user
        return self

    def for_room(self, room: Room) -> "BookingBuilder":
        self._room = room
        return self

    def stay(self, check_in: date, check_out: date, guests: int) -> "BookingBuilder":
        self._check_in, self._check_out, self._guests = check_in, check_out, guests
        return self

    def add_service(self, service: Service, quantity: int = 1) -> "BookingBuilder":
        self._services.append(
            ServiceItem(service.id, service.name, service.price, service.pricing_type, max(quantity, 1))
        )
        return self

    def add_service_item(self, item: ServiceItem) -> "BookingBuilder":
        self._services.append(item)
        return self

    def pay_with_bonus(self, requested: int, available: int | None = None) -> "BookingBuilder":
        self._bonus_requested = requested
        if available is None:
            available = self._user.bonus_balance if self._user else 0
        self._bonus_available = available
        return self

    # ---- products -----------------------------------------------------
    def quote(self) -> PriceQuote:
        if self._room is None or self._check_in is None or self._check_out is None:
            raise ValueError("room and dates are required")
        self._quote = (
            PriceQuoteBuilder(self.policy, service_registry=self.service_registry)
            .for_stay(self._check_in, self._check_out, self._guests)
            .with_room_price(self._room.price_per_night)
            .with_services(self._services)
            .pay_with_bonus(self._bonus_requested, self._bonus_available)
            .build()
        )
        return self._quote

    def build(self) -> Booking:
        if self._user is None:
            raise ValueError("user is required to build a booking")
        quote = self.quote()
        booking = Booking(
            user_id=self._user.id,
            room_id=self._room.id,  # type: ignore[union-attr]
            check_in=self._check_in,
            check_out=self._check_out,
            guests=self._guests,
            status=BookingStatus.PENDING.value,
        )
        booking.user = self._user
        booking.room = self._room  # type: ignore[assignment]
        apply_quote(booking, quote)
        return booking


def apply_quote(booking: Booking, quote: PriceQuote) -> None:
    """Copy money fields and service lines of a quote onto a booking."""
    booking.room_cost = quote.room_cost
    booking.services_cost = quote.services_cost
    booking.discount = quote.discount
    booking.bonus_used = quote.bonus_used
    booking.total_price = quote.total
    booking.bonus_earned = quote.bonus_to_earn
    booking.services = [
        BookingService(
            service_id=charge.item.service_id,
            name=charge.item.name,
            pricing_type=charge.item.pricing_type,
            quantity=charge.item.quantity,
            unit_price=charge.item.unit_price,
            total=charge.total,
        )
        for charge in quote.service_charges
    ]
