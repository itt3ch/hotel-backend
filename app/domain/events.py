"""Domain events and the event publisher.

Pattern: Observer — ``EventPublisher`` (Subject) notifies subscribed
``EventObserver``s about booking events. Side effects of a status change
(bonus accrual, bonus refund, audit trail) are decoupled from the code that
changes the status: ``BookingFacade`` just publishes an event.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class DomainEvent:
    booking_id: int
    user_id: int
    actor_id: int | None
    occurred_at: datetime = field(default_factory=datetime.now)

    @property
    def name(self) -> str:
        return type(self).__name__


@dataclass(frozen=True, slots=True)
class BookingCreated(DomainEvent):
    room_number: str = ""
    total_price: float = 0.0
    bonus_used: int = 0


@dataclass(frozen=True, slots=True)
class BookingStatusChanged(DomainEvent):
    old_status: str = ""
    new_status: str = ""
    bonus_used: int = 0
    bonus_earned: int = 0


@dataclass(frozen=True, slots=True)
class BookingExtended(DomainEvent):
    old_check_out: date | None = None
    new_check_out: date | None = None
    old_total: float = 0.0
    new_total: float = 0.0
    bonus_delta: int = 0


class EventObserver(ABC):
    """Pattern: Observer — abstract observer."""

    #: event classes this observer is interested in
    listens_to: tuple[type[DomainEvent], ...] = ()

    @abstractmethod
    def handle(self, event: DomainEvent) -> None: ...


class EventPublisher:
    """Pattern: Observer — Subject. Synchronous, in-process dispatch."""

    def __init__(self) -> None:
        self._observers: dict[type[DomainEvent], list[EventObserver]] = defaultdict(list)

    def subscribe(self, observer: EventObserver) -> None:
        for event_type in observer.listens_to:
            self._observers[event_type].append(observer)

    def unsubscribe(self, observer: EventObserver) -> None:
        for observers in self._observers.values():
            if observer in observers:
                observers.remove(observer)

    def publish(self, event: DomainEvent) -> None:
        for observer in list(self._observers.get(type(event), [])):
            observer.handle(event)
