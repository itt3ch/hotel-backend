"""Reports & dashboard use cases."""
from __future__ import annotations

from datetime import date
from typing import Any

from app.core.clock import Clock
from app.domain.enums import ACTIVE_BOOKING_STATUSES, BookingStatus
from app.domain.reports.base import percent
from app.domain.reports.data import ReportDataSource, ReportParams
from app.domain.reports.factory import ReportFactory
from app.domain.reports.reports import RevenueReport
from app.repositories.unit_of_work import AbstractUnitOfWork


class ReportService:
    def __init__(self, source: ReportDataSource, factory: ReportFactory, clock: Clock) -> None:
        self.source = source
        self.factory = factory
        self.clock = clock

    def generate(self, report_type: str, **params: Any) -> dict[str, Any]:
        report = self.factory.create(report_type, self.source)
        return report.generate(ReportParams(today=self.clock.today(), **params))


class DashboardService:
    def __init__(self, uow: AbstractUnitOfWork, reports: ReportService, clock: Clock) -> None:
        self.uow = uow
        self.reports = reports
        self.clock = clock

    def summary(self) -> dict[str, Any]:
        today: date = self.clock.today()
        rooms_total = len(self.uow.rooms.list_active())
        occupied = {
            b.room_id
            for b in self.uow.reports.bookings(
                (BookingStatus.CONFIRMED.value, BookingStatus.CHECKED_IN.value), today, today
            )
        }
        revenue = self.reports.generate(RevenueReport.code, year=today.year)
        return {
            "rooms_total": rooms_total,
            "rooms_occupied_today": len(occupied),
            "occupancy_today_percent": percent(len(occupied), rooms_total),
            "bookings_pending": self.uow.bookings.count_by_status(BookingStatus.PENDING.value),
            "bookings_active": self.uow.bookings.count_by_status(*ACTIVE_BOOKING_STATUSES[1:]),
            "revenue_current_month": revenue["months"][today.month - 1]["revenue"],
            "clients_total": self.uow.users.count_clients(),
        }
