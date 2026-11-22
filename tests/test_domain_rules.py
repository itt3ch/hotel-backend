"""State machine, validation chain and catalog specifications."""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import pytest

from app.domain.booking.states import BookingStateMachine
from app.domain.booking.validation import BookingValidationContext, create_booking_chain, extend_booking_chain
from app.domain.catalog.specifications import (
    ActiveRoom,
    AndSpecification,
    AvailableRoom,
    HasAllAmenities,
    MinCapacity,
    PriceRange,
)
from app.domain.exceptions import Conflict, TransitionNotAllowed, ValidationFailed

TODAY = date(2026, 11, 30)


@dataclass
class FakeBooking:
    status: str
    check_in: date = TODAY + timedelta(days=10)


# ------------------------------------------------------------------ State
@pytest.mark.parametrize(
    ("status", "action", "expected"),
    [
        ("pending", "confirm", "confirmed"),
        ("pending", "cancel", "cancelled"),
        ("confirmed", "check_in", "checked_in"),
        ("confirmed", "cancel", "cancelled"),
        ("checked_in", "complete", "completed"),
    ],
)
def test_allowed_transitions(status, action, expected):
    booking = FakeBooking(status)
    assert BookingStateMachine(booking).apply(action) == (status, expected)
    assert booking.status == expected


@pytest.mark.parametrize(
    ("status", "action"),
    [("pending", "complete"), ("checked_in", "cancel"), ("completed", "cancel"), ("cancelled", "confirm")],
)
def test_forbidden_transitions(status, action):
    with pytest.raises(TransitionNotAllowed):
        BookingStateMachine(FakeBooking(status)).apply(action)


def test_admin_allowed_actions_follow_state():
    now = datetime(2026, 11, 30, 10)
    assert BookingStateMachine(FakeBooking("pending")).allowed_actions(for_admin=True, now=now) == [
        "confirm", "cancel", "extend"]
    assert BookingStateMachine(FakeBooking("checked_in")).allowed_actions(for_admin=True, now=now) == [
        "complete", "extend"]
    assert BookingStateMachine(FakeBooking("completed")).allowed_actions(for_admin=True, now=now) == []


def test_client_cancel_window():
    booking = FakeBooking("confirmed", check_in=date(2026, 12, 1))
    machine = BookingStateMachine(booking)
    # check-in at 14:00 tomorrow -> 28h left at 10:00 today, 2h left at 12:00 tomorrow
    assert machine.allowed_actions(for_admin=False, now=datetime(2026, 11, 30, 10)) == ["cancel", "extend"]
    assert machine.allowed_actions(for_admin=False, now=datetime(2026, 12, 1, 12)) == ["extend"]
    assert BookingStateMachine(FakeBooking("checked_in")).allowed_actions(
        for_admin=False, now=datetime(2026, 11, 30, 10)) == ["extend"]


# ------------------------------------------------------- Chain of Responsibility
class FakeAvailability:
    def __init__(self, busy: bool = False) -> None:
        self.busy = busy
        self.calls: list[tuple] = []

    def has_overlap(self, room_id, check_in, check_out, exclude_booking_id=None):
        self.calls.append((room_id, check_in, check_out, exclude_booking_id))
        return self.busy


def ctx(**overrides) -> BookingValidationContext:
    values = dict(
        room_id=1, room_capacity=2, room_is_active=True, check_in=TODAY + timedelta(days=1),
        check_out=TODAY + timedelta(days=3), guests=2, today=TODAY, requested_bonus=0, bonus_balance=0,
    )
    values.update(overrides)
    return BookingValidationContext(**values)


def test_chain_passes_valid_request():
    checker = FakeAvailability()
    create_booking_chain(checker).validate(ctx())
    assert len(checker.calls) == 1


@pytest.mark.parametrize(
    ("overrides", "message_part"),
    [
        ({"check_out": TODAY + timedelta(days=1)}, "виїзду"),
        ({"check_in": TODAY - timedelta(days=1)}, "минулому"),
        ({"guests": 3}, "максимум"),
        ({"room_is_active": False}, "недоступний"),
    ],
)
def test_chain_rejects_invalid_requests(overrides, message_part):
    checker = FakeAvailability()
    with pytest.raises(ValidationFailed, match=message_part):
        create_booking_chain(checker).validate(ctx(**overrides))
    assert checker.calls == []  # chain stops before reaching availability


def test_chain_detects_unavailable_room():
    with pytest.raises(Conflict):
        create_booking_chain(FakeAvailability(busy=True)).validate(ctx())


def test_bonus_validator_clamps_to_balance_and_ignores_anonymous():
    c = ctx(requested_bonus=500, bonus_balance=120)
    create_booking_chain(FakeAvailability()).validate(c)
    assert c.approved_bonus == 120
    anon = ctx(requested_bonus=500, bonus_balance=0, is_authenticated=False)
    create_booking_chain(FakeAvailability()).validate(anon)
    assert anon.approved_bonus == 0


def test_extend_chain_checks_only_extra_nights():
    checker = FakeAvailability()
    old_out = TODAY + timedelta(days=3)
    c = ctx(check_out=TODAY + timedelta(days=5), previous_check_out=old_out, exclude_booking_id=7)
    extend_booking_chain(checker).validate(c)
    assert checker.calls == [(1, old_out, TODAY + timedelta(days=5), 7)]
    with pytest.raises(ValidationFailed):
        extend_booking_chain(checker).validate(ctx(check_out=old_out, previous_check_out=old_out))


# ------------------------------------------------------------- Composite
@dataclass
class FakeRoom:
    id: int
    price_per_night: float
    capacity: int
    category_id: int = 1
    is_active: bool = True
    amenity_ids: set = field(default_factory=set)


def test_composite_specification_filters_rooms():
    rooms = [
        FakeRoom(1, 900, 1, amenity_ids={1}),
        FakeRoom(2, 2000, 2, amenity_ids={1, 2}),
        FakeRoom(3, 2500, 4, amenity_ids={1, 2, 3}),
        FakeRoom(4, 2200, 3, amenity_ids={1, 2}, is_active=False),
        FakeRoom(5, 2100, 2, amenity_ids={1, 2}),
    ]
    spec = AndSpecification([ActiveRoom(), PriceRange(1000, 3000), MinCapacity(2), HasAllAmenities([1, 2])])
    spec.add(AvailableRoom({5}))
    assert [r.id for r in spec.filter(rooms)] == [2, 3]
    assert [r.id for r in (PriceRange(max_price=1000) | MinCapacity(4)).filter(rooms)] == [1, 3]
    assert [r.id for r in (~ActiveRoom()).filter(rooms)] == [4]
