"""Booking validation chain.

Pattern: Chain of Responsibility — each validator checks one rule and passes
the request to the next one: ``DatesValidator → CapacityValidator →
AvailabilityValidator → BonusValidator``. The facade only knows the head of the
chain; rules can be added/re-ordered (e.g. a different chain for extension)
without changing the facade.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from app.domain.exceptions import Conflict, ValidationFailed


class AvailabilityChecker(Protocol):
    """Port used by ``AvailabilityValidator`` (implemented by BookingRepository)."""

    def has_overlap(
        self, room_id: int, check_in: date, check_out: date, exclude_booking_id: int | None = None
    ) -> bool: ...


@dataclass(slots=True)
class BookingValidationContext:
    room_id: int
    room_capacity: int
    room_is_active: bool
    check_in: date
    check_out: date
    guests: int
    today: date
    requested_bonus: int = 0
    bonus_balance: int = 0
    is_authenticated: bool = True
    #: when extending: booking to ignore + the previous check-out date
    exclude_booking_id: int | None = None
    previous_check_out: date | None = None
    max_nights: int = 60
    #: result: the bonus amount the chain allows (BonusValidator normalises it)
    approved_bonus: int = 0

    @property
    def availability_from(self) -> date:
        """Start of the period that must be free (only the extra nights when extending)."""
        return self.previous_check_out or self.check_in


class BookingValidator(ABC):
    """Pattern: Chain of Responsibility — abstract handler."""

    def __init__(self) -> None:
        self._next: BookingValidator | None = None

    def set_next(self, nxt: "BookingValidator") -> "BookingValidator":
        self._next = nxt
        return nxt

    def validate(self, ctx: BookingValidationContext) -> None:
        self.check(ctx)
        if self._next is not None:
            self._next.validate(ctx)

    @abstractmethod
    def check(self, ctx: BookingValidationContext) -> None: ...


class DatesValidator(BookingValidator):
    def check(self, ctx: BookingValidationContext) -> None:
        if ctx.check_out <= ctx.check_in:
            raise ValidationFailed("Дата виїзду має бути пізніше за дату заїзду")
        if ctx.check_in < ctx.today:
            raise ValidationFailed("Дата заїзду не може бути в минулому")
        if (ctx.check_out - ctx.check_in).days > ctx.max_nights:
            raise ValidationFailed(f"Максимальна тривалість проживання — {ctx.max_nights} ночей")


class ExtensionDatesValidator(BookingValidator):
    def check(self, ctx: BookingValidationContext) -> None:
        if ctx.previous_check_out is None or ctx.check_out <= ctx.previous_check_out:
            raise ValidationFailed("Нова дата виїзду має бути пізніше за поточну")
        if ctx.check_out <= ctx.today:
            raise ValidationFailed("Нова дата виїзду має бути в майбутньому")
        if (ctx.check_out - ctx.check_in).days > ctx.max_nights:
            raise ValidationFailed(f"Максимальна тривалість проживання — {ctx.max_nights} ночей")


class RoomActiveValidator(BookingValidator):
    def check(self, ctx: BookingValidationContext) -> None:
        if not ctx.room_is_active:
            raise ValidationFailed("Номер недоступний для бронювання")


class CapacityValidator(BookingValidator):
    def check(self, ctx: BookingValidationContext) -> None:
        if ctx.guests < 1:
            raise ValidationFailed("Кількість гостей має бути не менше 1")
        if ctx.guests > ctx.room_capacity:
            raise ValidationFailed(f"Номер розрахований максимум на {ctx.room_capacity} гостей")


class AvailabilityValidator(BookingValidator):
    def __init__(self, checker: AvailabilityChecker) -> None:
        super().__init__()
        self.checker = checker

    def check(self, ctx: BookingValidationContext) -> None:
        if self.checker.has_overlap(ctx.room_id, ctx.availability_from, ctx.check_out, ctx.exclude_booking_id):
            raise Conflict("Номер вже заброньовано на обрані дати")


class BonusValidator(BookingValidator):
    """Normalises the requested bonus: anonymous users cannot pay with bonuses,
    nobody can spend more points than they have."""

    def check(self, ctx: BookingValidationContext) -> None:
        if ctx.requested_bonus < 0:
            raise ValidationFailed("Кількість бонусів не може бути від'ємною")
        if not ctx.is_authenticated:
            ctx.approved_bonus = 0
            return
        ctx.approved_bonus = min(ctx.requested_bonus, ctx.bonus_balance)


def build_chain(*validators: BookingValidator) -> BookingValidator:
    head = validators[0]
    current = head
    for validator in validators[1:]:
        current = current.set_next(validator)
    return head


def create_booking_chain(checker: AvailabilityChecker) -> BookingValidator:
    return build_chain(
        DatesValidator(), RoomActiveValidator(), CapacityValidator(), AvailabilityValidator(checker), BonusValidator()
    )


def extend_booking_chain(checker: AvailabilityChecker) -> BookingValidator:
    return build_chain(ExtensionDatesValidator(), AvailabilityValidator(checker))
