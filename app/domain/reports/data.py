"""Plain records the reports work with + the data-source port."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RoomRecord:
    id: int
    number: str
    category: str
    is_active: bool


@dataclass(frozen=True, slots=True)
class BookingRecord:
    id: int
    user_id: int
    room_id: int
    category: str
    check_in: date
    check_out: date
    status: str
    total_price: float

    @property
    def nights(self) -> int:
        return (self.check_out - self.check_in).days


@dataclass(frozen=True, slots=True)
class CustomerRecord:
    user_id: int
    full_name: str
    email: str
    phone: str | None
    bonus_balance: int


@dataclass(frozen=True, slots=True)
class ReportParams:
    today: date
    date_from: date | None = None
    date_to: date | None = None
    year: int | None = None
    min_bookings: int | None = None


class ReportDataSource(Protocol):
    """Port implemented by the persistence layer (``SqlAlchemyReportDataSource``)."""

    def rooms(self) -> list[RoomRecord]: ...

    def categories(self) -> list[str]: ...

    def bookings(
        self, statuses: tuple[str, ...], date_from: date | None = None, date_to: date | None = None
    ) -> list[BookingRecord]:
        """Bookings with given statuses whose stay overlaps ``[date_from, date_to]`` (inclusive)."""
        ...

    def customers(self) -> list[CustomerRecord]: ...
