"""SQLAlchemy implementations of the repository ports.

Pattern (architectural): Repository — hides persistence details behind a
collection-like interface so services/domain never build SQL themselves.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date
from typing import Generic, TypeVar

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Amenity,
    AuditLog,
    BonusTransaction,
    Booking,
    BookingService,
    HotelSettings,
    Room,
    RoomCategory,
    RoomPhoto,
    Service,
    User,
)
from app.models.enums import ACTIVE_BOOKING_STATUSES, BookingStatus, UserRole
from app.repositories import interfaces as ports

T = TypeVar("T")


class SqlAlchemyRepository(Generic[T]):
    model: type[T]

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, entity_id: int) -> T | None:
        return self.session.get(self.model, entity_id)

    def list(self) -> Sequence[T]:
        return self.session.scalars(select(self.model).order_by(self.model.id)).unique().all()  # type: ignore[attr-defined]

    def add(self, entity: T) -> T:
        self.session.add(entity)
        self.session.flush()
        return entity

    def delete(self, entity: T) -> None:
        self.session.delete(entity)
        self.session.flush()


class SqlAlchemyUserRepository(SqlAlchemyRepository[User], ports.UserRepository):
    model = User

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(func.lower(User.email) == email.lower()))

    def search(self, query: str | None = None) -> Sequence[User]:
        stmt = select(User).order_by(User.full_name)
        if query:
            like = f"%{query.lower()}%"
            stmt = stmt.where(
                or_(func.lower(User.full_name).like(like), func.lower(User.email).like(like), User.phone.like(like))
            )
        return self.session.scalars(stmt).all()

    def count_clients(self) -> int:
        return self.session.scalar(select(func.count(User.id)).where(User.role == UserRole.CLIENT.value)) or 0


class SqlAlchemyCategoryRepository(SqlAlchemyRepository[RoomCategory], ports.CategoryRepository):
    model = RoomCategory

    def get_by_code(self, code: str) -> RoomCategory | None:
        return self.session.scalar(select(RoomCategory).where(RoomCategory.code == code))

    def rooms_count(self, category_id: int) -> int:
        return self.session.scalar(select(func.count(Room.id)).where(Room.category_id == category_id)) or 0


class SqlAlchemyAmenityRepository(SqlAlchemyRepository[Amenity], ports.AmenityRepository):
    model = Amenity

    def get_many(self, ids: Iterable[int]) -> Sequence[Amenity]:
        ids = list(ids)
        if not ids:
            return []
        return self.session.scalars(select(Amenity).where(Amenity.id.in_(ids))).all()


class SqlAlchemyRoomRepository(SqlAlchemyRepository[Room], ports.RoomRepository):
    model = Room

    def list(self) -> Sequence[Room]:
        return self.session.scalars(select(Room).order_by(Room.number)).unique().all()

    def list_active(self) -> Sequence[Room]:
        return self.session.scalars(select(Room).where(Room.is_active.is_(True)).order_by(Room.number)).unique().all()

    def get_by_number(self, number: str) -> Room | None:
        return self.session.scalar(select(Room).where(Room.number == number))

    def get_photo(self, photo_id: int) -> RoomPhoto | None:
        return self.session.get(RoomPhoto, photo_id)

    def delete_photo(self, photo: RoomPhoto) -> None:
        room = photo.room
        room.photos.remove(photo)
        self.session.flush()


class SqlAlchemyServiceRepository(SqlAlchemyRepository[Service], ports.ServiceRepository):
    model = Service

    def list_active(self) -> Sequence[Service]:
        return self.session.scalars(select(Service).where(Service.is_active.is_(True)).order_by(Service.id)).all()

    def get_many(self, ids: Iterable[int]) -> Sequence[Service]:
        ids = list(ids)
        if not ids:
            return []
        return self.session.scalars(select(Service).where(Service.id.in_(ids))).all()

    def is_used(self, service_id: int) -> bool:
        count = self.session.scalar(
            select(func.count(BookingService.id)).where(BookingService.service_id == service_id)
        )
        return bool(count)


class SqlAlchemyBookingRepository(SqlAlchemyRepository[Booking], ports.BookingRepository):
    model = Booking

    def has_overlap(
        self, room_id: int, check_in: date, check_out: date, exclude_booking_id: int | None = None
    ) -> bool:
        stmt = select(func.count(Booking.id)).where(
            Booking.room_id == room_id,
            Booking.status.in_(ACTIVE_BOOKING_STATUSES),
            Booking.check_in < check_out,
            check_in < Booking.check_out,
        )
        if exclude_booking_id is not None:
            stmt = stmt.where(Booking.id != exclude_booking_id)
        return bool(self.session.scalar(stmt))

    def busy_room_ids(self, check_in: date, check_out: date) -> set[int]:
        stmt = select(Booking.room_id).where(
            Booking.status.in_(ACTIVE_BOOKING_STATUSES),
            Booking.check_in < check_out,
            check_in < Booking.check_out,
        )
        return set(self.session.scalars(stmt).all())

    def list_for_user(self, user_id: int) -> Sequence[Booking]:
        stmt = select(Booking).where(Booking.user_id == user_id).order_by(Booking.created_at.desc(), Booking.id.desc())
        return self.session.scalars(stmt).unique().all()

    def search(
        self,
        status: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        text: str | None = None,
    ) -> Sequence[Booking]:
        stmt = select(Booking).join(Booking.user).join(Booking.room)
        if status:
            stmt = stmt.where(Booking.status == status)
        if date_from:
            stmt = stmt.where(Booking.check_out > date_from)
        if date_to:
            stmt = stmt.where(Booking.check_in <= date_to)
        if text:
            like = f"%{text.lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(User.full_name).like(like),
                    func.lower(User.email).like(like),
                    Room.number.like(like),
                )
            )
        stmt = stmt.order_by(Booking.check_in.desc(), Booking.id.desc())
        return self.session.scalars(stmt).unique().all()

    def upcoming_for_room(self, room_id: int, today: date) -> Sequence[Booking]:
        stmt = (
            select(Booking)
            .where(
                Booking.room_id == room_id,
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                Booking.check_out >= today,
            )
            .order_by(Booking.check_in)
        )
        return self.session.scalars(stmt).unique().all()

    def count_for_room(self, room_id: int) -> int:
        return self.session.scalar(select(func.count(Booking.id)).where(Booking.room_id == room_id)) or 0

    def count_by_status(self, *statuses: str) -> int:
        return self.session.scalar(select(func.count(Booking.id)).where(Booking.status.in_(statuses))) or 0

    def user_stats(self) -> dict[int, tuple[int, float]]:
        counts = dict(
            self.session.execute(select(Booking.user_id, func.count(Booking.id)).group_by(Booking.user_id)).all()
        )
        spent = dict(
            self.session.execute(
                select(Booking.user_id, func.coalesce(func.sum(Booking.total_price), 0))
                .where(Booking.status == BookingStatus.COMPLETED.value)
                .group_by(Booking.user_id)
            ).all()
        )
        return {uid: (int(cnt), round(float(spent.get(uid, 0)), 2)) for uid, cnt in counts.items()}


class SqlAlchemyBonusTransactionRepository(SqlAlchemyRepository[BonusTransaction], ports.BonusTransactionRepository):
    model = BonusTransaction

    def list_for_user(self, user_id: int) -> Sequence[BonusTransaction]:
        stmt = (
            select(BonusTransaction)
            .where(BonusTransaction.user_id == user_id)
            .order_by(BonusTransaction.created_at.desc(), BonusTransaction.id.desc())
        )
        return self.session.scalars(stmt).all()


class SqlAlchemyAuditLogRepository(SqlAlchemyRepository[AuditLog], ports.AuditLogRepository):
    model = AuditLog

    def latest(self, limit: int = 100) -> Sequence[AuditLog]:
        return self.session.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()


class SqlAlchemySettingsRepository(ports.SettingsRepository):
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self) -> HotelSettings:
        settings = self.session.get(HotelSettings, 1)
        if settings is None:
            settings = HotelSettings(id=1)
            self.session.add(settings)
            self.session.flush()
        return settings
