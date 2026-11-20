"""Read-model adapter feeding the report subsystem (implements ``ReportDataSource``)."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import UserRole
from app.domain.reports.data import BookingRecord, CustomerRecord, RoomRecord
from app.models import Booking, Room, RoomCategory, User


class SqlAlchemyReportDataSource:
    def __init__(self, session: Session) -> None:
        self.session = session

    def rooms(self) -> list[RoomRecord]:
        rows = self.session.execute(
            select(Room.id, Room.number, RoomCategory.name, Room.is_active).join(RoomCategory)
        ).all()
        return [RoomRecord(*row) for row in rows]

    def categories(self) -> list[str]:
        return list(self.session.scalars(select(RoomCategory.name).order_by(RoomCategory.id)).all())

    def bookings(
        self, statuses: tuple[str, ...], date_from: date | None = None, date_to: date | None = None
    ) -> list[BookingRecord]:
        stmt = (
            select(
                Booking.id,
                Booking.user_id,
                Booking.room_id,
                RoomCategory.name,
                Booking.check_in,
                Booking.check_out,
                Booking.status,
                Booking.total_price,
            )
            .join(Room, Booking.room_id == Room.id)
            .join(RoomCategory, Room.category_id == RoomCategory.id)
            .where(Booking.status.in_(statuses))
        )
        if date_from is not None:
            stmt = stmt.where(Booking.check_out > date_from)
        if date_to is not None:
            stmt = stmt.where(Booking.check_in < date_to + timedelta(days=1))
        return [BookingRecord(*row) for row in self.session.execute(stmt).all()]

    def customers(self) -> list[CustomerRecord]:
        rows = self.session.execute(
            select(User.id, User.full_name, User.email, User.phone, User.bonus_balance).where(
                User.role == UserRole.CLIENT.value
            )
        ).all()
        return [CustomerRecord(*row) for row in rows]
