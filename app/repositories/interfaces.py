"""Repository abstractions (ports).

Services depend on these interfaces, not on SQLAlchemy (Dependency Inversion
Principle). Concrete implementations live in ``app.repositories.sqlalchemy``.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from datetime import date
from typing import Generic, TypeVar

from app.models import (
    Amenity,
    AuditLog,
    BonusTransaction,
    Booking,
    HotelSettings,
    Room,
    RoomCategory,
    RoomPhoto,
    Service,
    User,
)

T = TypeVar("T")


class AbstractRepository(ABC, Generic[T]):
    """Generic CRUD port."""

    @abstractmethod
    def get(self, entity_id: int) -> T | None: ...

    @abstractmethod
    def list(self) -> Sequence[T]: ...

    @abstractmethod
    def add(self, entity: T) -> T: ...

    @abstractmethod
    def delete(self, entity: T) -> None: ...


class UserRepository(AbstractRepository[User], ABC):
    @abstractmethod
    def get_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    def search(self, query: str | None = None) -> Sequence[User]: ...

    @abstractmethod
    def count_clients(self) -> int: ...


class CategoryRepository(AbstractRepository[RoomCategory], ABC):
    @abstractmethod
    def get_by_code(self, code: str) -> RoomCategory | None: ...

    @abstractmethod
    def rooms_count(self, category_id: int) -> int: ...


class AmenityRepository(AbstractRepository[Amenity], ABC):
    @abstractmethod
    def get_many(self, ids: Iterable[int]) -> Sequence[Amenity]: ...


class RoomRepository(AbstractRepository[Room], ABC):
    @abstractmethod
    def list_active(self) -> Sequence[Room]: ...

    @abstractmethod
    def get_by_number(self, number: str) -> Room | None: ...

    @abstractmethod
    def get_photo(self, photo_id: int) -> RoomPhoto | None: ...

    @abstractmethod
    def delete_photo(self, photo: RoomPhoto) -> None: ...


class ServiceRepository(AbstractRepository[Service], ABC):
    @abstractmethod
    def list_active(self) -> Sequence[Service]: ...

    @abstractmethod
    def get_many(self, ids: Iterable[int]) -> Sequence[Service]: ...

    @abstractmethod
    def is_used(self, service_id: int) -> bool: ...


class BookingRepository(AbstractRepository[Booking], ABC):
    @abstractmethod
    def has_overlap(
        self, room_id: int, check_in: date, check_out: date, exclude_booking_id: int | None = None
    ) -> bool: ...

    @abstractmethod
    def busy_room_ids(self, check_in: date, check_out: date) -> set[int]: ...

    @abstractmethod
    def list_for_user(self, user_id: int) -> Sequence[Booking]: ...

    @abstractmethod
    def search(
        self,
        status: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        text: str | None = None,
    ) -> Sequence[Booking]: ...

    @abstractmethod
    def upcoming_for_room(self, room_id: int, today: date) -> Sequence[Booking]: ...

    @abstractmethod
    def count_for_room(self, room_id: int) -> int: ...

    @abstractmethod
    def count_by_status(self, *statuses: str) -> int: ...

    @abstractmethod
    def user_stats(self) -> dict[int, tuple[int, float]]:
        """Return ``{user_id: (bookings_count, total_spent)}``."""


class BonusTransactionRepository(AbstractRepository[BonusTransaction], ABC):
    @abstractmethod
    def list_for_user(self, user_id: int) -> Sequence[BonusTransaction]: ...


class AuditLogRepository(AbstractRepository[AuditLog], ABC):
    @abstractmethod
    def latest(self, limit: int = 100) -> Sequence[AuditLog]: ...


class SettingsRepository(ABC):
    @abstractmethod
    def get(self) -> HotelSettings: ...
