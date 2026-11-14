"""Public catalog use cases (rooms, categories, amenities, services)."""
from __future__ import annotations

from collections.abc import Sequence

from app.core.clock import Clock
from app.domain.catalog.filter_builder import SORTERS, RoomFilterBuilder
from app.domain.exceptions import NotFound
from app.models import Amenity, Booking, Room, RoomCategory, Service
from app.repositories.unit_of_work import AbstractUnitOfWork
from app.schemas.catalog import RoomFilterParams


class CatalogService:
    def __init__(self, uow: AbstractUnitOfWork, clock: Clock) -> None:
        self.uow = uow
        self.clock = clock

    def categories(self) -> Sequence[RoomCategory]:
        return self.uow.categories.list()

    def amenities(self) -> Sequence[Amenity]:
        return self.uow.amenities.list()

    def active_services(self) -> Sequence[Service]:
        return self.uow.services.list_active()

    def search_rooms(self, params: RoomFilterParams) -> list[Room]:
        spec = (
            RoomFilterBuilder()
            .category(params.category_id)
            .price(params.min_price, params.max_price)
            .guests(params.guests)
            .amenities(params.amenities)
            .available(params.check_in, params.check_out, self.uow.bookings.busy_room_ids)
            .build()
        )
        rooms = spec.filter(self.uow.rooms.list_active())
        if params.sort in SORTERS:
            key, reverse = SORTERS[params.sort]
            rooms.sort(key=key, reverse=reverse)
        return rooms

    def get_room(self, room_id: int, include_inactive: bool = False) -> Room:
        room = self.uow.rooms.get(room_id)
        if room is None or (not room.is_active and not include_inactive):
            raise NotFound("Номер не знайдено")
        return room

    def booked_dates(self, room_id: int) -> Sequence[Booking]:
        self.get_room(room_id, include_inactive=True)
        return self.uow.bookings.upcoming_for_room(room_id, self.clock.today())
