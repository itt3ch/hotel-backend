"""Booking lifecycle.

Pattern: State — every booking status is an object that knows which actions are
legal in it and which state each action leads to. ``BookingStateMachine``
(the Context) delegates to the current state, so the rules
``pending→confirmed|cancelled; confirmed→checked_in|cancelled;
checked_in→completed`` live in one place and ``allowed_actions`` in
``BookingOut`` is derived from the very same objects.
"""
from __future__ import annotations

from abc import ABC
from datetime import datetime
from typing import ClassVar

from app.domain.exceptions import TransitionNotAllowed
from app.domain.enums import BookingStatus


class BookingAction:
    CONFIRM = "confirm"
    CHECK_IN = "check_in"
    COMPLETE = "complete"
    CANCEL = "cancel"
    EXTEND = "extend"

    TRANSITIONS: ClassVar[tuple[str, ...]] = (CONFIRM, CHECK_IN, COMPLETE, CANCEL)
    ADMIN_ORDER: ClassVar[tuple[str, ...]] = (CONFIRM, CHECK_IN, COMPLETE, CANCEL, EXTEND)
    LABELS: ClassVar[dict[str, str]] = {
        CONFIRM: "підтвердити",
        CHECK_IN: "заселити",
        COMPLETE: "завершити",
        CANCEL: "скасувати",
        EXTEND: "продовжити",
    }


STATUS_LABELS = {
    BookingStatus.PENDING.value: "Очікує підтвердження",
    BookingStatus.CONFIRMED.value: "Підтверджено",
    BookingStatus.CHECKED_IN.value: "Заселено",
    BookingStatus.COMPLETED.value: "Завершено",
    BookingStatus.CANCELLED.value: "Скасовано",
}


class BookingState(ABC):
    """Pattern: State — abstract state."""

    status: ClassVar[str]
    #: action -> target status
    transitions: ClassVar[dict[str, str]] = {}
    can_extend: ClassVar[bool] = False
    #: may a client cancel the booking himself (in addition to the time window)?
    client_can_cancel: ClassVar[bool] = False

    def can(self, action: str) -> bool:
        if action == BookingAction.EXTEND:
            return self.can_extend
        return action in self.transitions

    def next_status(self, action: str) -> str:
        if action not in self.transitions:
            label = BookingAction.LABELS.get(action, action)
            raise TransitionNotAllowed(
                f"Неможливо {label} бронювання у статусі «{STATUS_LABELS[self.status]}»"
            )
        return self.transitions[action]

    @property
    def is_terminal(self) -> bool:
        return not self.transitions and not self.can_extend

    def admin_actions(self) -> list[str]:
        return [a for a in BookingAction.ADMIN_ORDER if self.can(a)]


class PendingState(BookingState):
    status = BookingStatus.PENDING.value
    transitions = {
        BookingAction.CONFIRM: BookingStatus.CONFIRMED.value,
        BookingAction.CANCEL: BookingStatus.CANCELLED.value,
    }
    can_extend = True
    client_can_cancel = True


class ConfirmedState(BookingState):
    status = BookingStatus.CONFIRMED.value
    transitions = {
        BookingAction.CHECK_IN: BookingStatus.CHECKED_IN.value,
        BookingAction.CANCEL: BookingStatus.CANCELLED.value,
    }
    can_extend = True
    client_can_cancel = True


class CheckedInState(BookingState):
    status = BookingStatus.CHECKED_IN.value
    transitions = {BookingAction.COMPLETE: BookingStatus.COMPLETED.value}
    can_extend = True


class CompletedState(BookingState):
    status = BookingStatus.COMPLETED.value


class CancelledState(BookingState):
    status = BookingStatus.CANCELLED.value


_STATES: dict[str, BookingState] = {
    s.status: s for s in (PendingState(), ConfirmedState(), CheckedInState(), CompletedState(), CancelledState())
}


def state_of(status: str) -> BookingState:
    return _STATES[status]


class BookingStateMachine:
    """Pattern: State — the Context object wrapping a booking-like entity.

    Works with anything exposing ``status`` and ``check_in`` attributes, so the
    domain stays independent from the ORM.
    """

    def __init__(self, booking) -> None:
        self.booking = booking

    @property
    def state(self) -> BookingState:
        return state_of(self.booking.status)

    def apply(self, action: str) -> tuple[str, str]:
        """Perform a transition; returns ``(old_status, new_status)``."""
        old = self.booking.status
        new = self.state.next_status(action)
        self.booking.status = new
        return old, new

    def ensure_can_extend(self) -> None:
        if not self.state.can_extend:
            raise TransitionNotAllowed(
                f"Неможливо продовжити бронювання у статусі «{STATUS_LABELS[self.booking.status]}»"
            )

    def client_cancel_allowed(self, now: datetime, check_in_hour: int, free_cancellation_hours: int) -> bool:
        if not self.state.client_can_cancel:
            return False
        check_in_moment = datetime.combine(self.booking.check_in, datetime.min.time()).replace(hour=check_in_hour)
        hours_left = (check_in_moment - now).total_seconds() / 3600
        return hours_left >= free_cancellation_hours

    def allowed_actions(
        self, *, for_admin: bool, now: datetime, check_in_hour: int = 14, free_cancellation_hours: int = 24
    ) -> list[str]:
        if for_admin:
            return self.state.admin_actions()
        actions: list[str] = []
        if self.client_cancel_allowed(now, check_in_hour, free_cancellation_hours):
            actions.append(BookingAction.CANCEL)
        if self.state.can_extend:
            actions.append(BookingAction.EXTEND)
        return actions
