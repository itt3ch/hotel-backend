"""Enumerations shared by ORM models, domain and schemas."""
from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    CLIENT = "client"
    ADMIN = "admin"


class BookingStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CHECKED_IN = "checked_in"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


#: Statuses that block a room for the booked period.
ACTIVE_BOOKING_STATUSES: tuple[str, ...] = (
    BookingStatus.PENDING.value,
    BookingStatus.CONFIRMED.value,
    BookingStatus.CHECKED_IN.value,
)

#: Statuses counted as income in financial reports.
REVENUE_BOOKING_STATUSES: tuple[str, ...] = (
    BookingStatus.CONFIRMED.value,
    BookingStatus.CHECKED_IN.value,
    BookingStatus.COMPLETED.value,
)


class ServiceCategory(StrEnum):
    MEAL = "meal"
    TRANSFER = "transfer"
    SPA = "spa"
    OTHER = "other"


class PricingType(StrEnum):
    PER_STAY = "per_stay"
    PER_NIGHT = "per_night"
    PER_PERSON_NIGHT = "per_person_night"


class BonusTransactionType(StrEnum):
    EARN = "earn"
    SPEND = "spend"
    REFUND = "refund"
    ADJUST = "adjust"
