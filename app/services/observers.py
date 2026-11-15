"""Concrete observers of booking domain events.

Pattern: Observer — ConcreteObservers. Each reacts to the events it is
subscribed to; the ``BookingFacade`` does not know they exist.
"""
from __future__ import annotations

import logging

from app.domain.booking.states import STATUS_LABELS
from app.domain.enums import BookingStatus
from app.domain.events import (
    BookingCreated,
    BookingExtended,
    BookingStatusChanged,
    DomainEvent,
    EventObserver,
    EventPublisher,
)
from app.models import AuditLog
from app.repositories.unit_of_work import AbstractUnitOfWork
from app.services.bonus_service import BonusService

logger = logging.getLogger("hotel.events")


class BonusSpendObserver(EventObserver):
    """Debits bonus points used to pay for a new booking (or for an extension)."""

    listens_to = (BookingCreated, BookingExtended)

    def __init__(self, bonuses: BonusService) -> None:
        self.bonuses = bonuses

    def handle(self, event: DomainEvent) -> None:
        if isinstance(event, BookingCreated) and event.bonus_used > 0:
            self.bonuses.spend(
                event.user_id, event.bonus_used, event.booking_id, f"Оплата бронювання №{event.booking_id}"
            )
        elif isinstance(event, BookingExtended) and event.bonus_delta > 0:
            self.bonuses.spend(
                event.user_id, event.bonus_delta, event.booking_id, f"Оплата продовження бронювання №{event.booking_id}"
            )


class BonusAccrualObserver(EventObserver):
    """Credits ``bonus_earned`` when a booking becomes *completed*."""

    listens_to = (BookingStatusChanged,)

    def __init__(self, bonuses: BonusService) -> None:
        self.bonuses = bonuses

    def handle(self, event: DomainEvent) -> None:
        assert isinstance(event, BookingStatusChanged)
        if event.new_status == BookingStatus.COMPLETED.value and event.bonus_earned > 0:
            self.bonuses.earn(
                event.user_id, event.bonus_earned, event.booking_id, f"Нарахування за бронювання №{event.booking_id}"
            )


class BonusRefundObserver(EventObserver):
    """Returns spent bonus points when a booking is cancelled."""

    listens_to = (BookingStatusChanged,)

    def __init__(self, bonuses: BonusService) -> None:
        self.bonuses = bonuses

    def handle(self, event: DomainEvent) -> None:
        assert isinstance(event, BookingStatusChanged)
        if event.new_status == BookingStatus.CANCELLED.value and event.bonus_used > 0:
            self.bonuses.refund(
                event.user_id, event.bonus_used, event.booking_id, f"Повернення бонусів: скасування №{event.booking_id}"
            )


class AuditLogObserver(EventObserver):
    """Writes every booking event to the ``audit_log`` table and the app log."""

    listens_to = (BookingCreated, BookingStatusChanged, BookingExtended)

    def __init__(self, uow: AbstractUnitOfWork) -> None:
        self.uow = uow

    @staticmethod
    def describe(event: DomainEvent) -> str:
        if isinstance(event, BookingCreated):
            return f"Створено бронювання №{event.booking_id} (номер {event.room_number}) на суму {event.total_price:.2f} грн"
        if isinstance(event, BookingStatusChanged):
            return (
                f"Бронювання №{event.booking_id}: «{STATUS_LABELS[event.old_status]}» → "
                f"«{STATUS_LABELS[event.new_status]}»"
            )
        if isinstance(event, BookingExtended):
            return (
                f"Бронювання №{event.booking_id} продовжено: виїзд {event.old_check_out} → {event.new_check_out}, "
                f"сума {event.old_total:.2f} → {event.new_total:.2f} грн"
            )
        return event.name

    def handle(self, event: DomainEvent) -> None:
        message = self.describe(event)
        logger.info(message)
        self.uow.audit_log.add(
            AuditLog(event=event.name, booking_id=event.booking_id, actor_id=event.actor_id, message=message)
        )


def build_event_publisher(uow: AbstractUnitOfWork) -> EventPublisher:
    """Subscribe all standard observers to a fresh publisher (per unit of work)."""
    publisher = EventPublisher()
    bonuses = BonusService(uow)
    for observer in (
        BonusSpendObserver(bonuses),
        BonusAccrualObserver(bonuses),
        BonusRefundObserver(bonuses),
        AuditLogObserver(uow),
    ):
        publisher.subscribe(observer)
    return publisher
