"""Administrator use cases for managing the catalog (rooms, categories, amenities, services)."""
from __future__ import annotations

from collections.abc import Sequence

from app.domain.exceptions import Conflict, NotFound, ValidationFailed
from app.models import Amenity, Room, RoomCategory, RoomPhoto, Service
from app.repositories.unit_of_work import AbstractUnitOfWork
from app.schemas.catalog import AmenityIn, CategoryIn, RoomIn, ServiceIn
from app.services.storage import FileStorage


class AdminCatalogService:
    def __init__(self, uow: AbstractUnitOfWork, storage: FileStorage) -> None:
        self.uow = uow
        self.storage = storage

    # ---------------------------------------------------------------- rooms
    def rooms(self) -> Sequence[Room]:
        return self.uow.rooms.list()

    def _room(self, room_id: int) -> Room:
        room = self.uow.rooms.get(room_id)
        if room is None:
            raise NotFound("Номер не знайдено")
        return room

    def _fill_room(self, room: Room, data: RoomIn) -> None:
        category = self.uow.categories.get(data.category_id)
        if category is None:
            raise ValidationFailed("Категорію не знайдено")
        other = self.uow.rooms.get_by_number(data.number.strip())
        if other is not None and other.id != room.id:
            raise Conflict(f"Номер {data.number} вже існує")
        amenities = list(self.uow.amenities.get_many(data.amenity_ids))
        if len(amenities) != len(set(data.amenity_ids)):
            raise ValidationFailed("Деякі зручності не знайдено")
        room.number = data.number.strip()
        room.title = data.title
        room.description = data.description
        room.category = category
        room.price_per_night = data.price_per_night
        room.capacity = data.capacity
        room.floor = data.floor
        room.area = data.area
        room.is_active = data.is_active
        room.amenities = amenities

    def create_room(self, data: RoomIn) -> Room:
        room = Room()
        self._fill_room(room, data)
        self.uow.rooms.add(room)
        self.uow.commit()
        return room

    def update_room(self, room_id: int, data: RoomIn) -> Room:
        room = self._room(room_id)
        self._fill_room(room, data)
        self.uow.commit()
        return room

    def delete_room(self, room_id: int) -> None:
        room = self._room(room_id)
        if self.uow.bookings.count_for_room(room_id):
            room.is_active = False  # soft delete: keep booking history consistent
        else:
            for photo in list(room.photos):
                self.storage.delete(photo.url)
            self.uow.rooms.delete(room)
        self.uow.commit()

    def add_photo_url(self, room_id: int, url: str) -> RoomPhoto:
        room = self._room(room_id)
        photo = RoomPhoto(url=url.strip(), position=len(room.photos))
        room.photos.append(photo)
        self.uow.flush()
        self.uow.commit()
        return photo

    def upload_photo(self, room_id: int, filename: str, content: bytes) -> RoomPhoto:
        self._room(room_id)
        url = self.storage.save(filename, content)
        return self.add_photo_url(room_id, url)

    def delete_photo(self, photo_id: int) -> None:
        photo = self.uow.rooms.get_photo(photo_id)
        if photo is None:
            raise NotFound("Фото не знайдено")
        url = photo.url
        self.uow.rooms.delete_photo(photo)
        self.uow.commit()
        self.storage.delete(url)

    # ----------------------------------------------------------- categories
    def categories(self) -> Sequence[RoomCategory]:
        return self.uow.categories.list()

    def _category(self, category_id: int) -> RoomCategory:
        category = self.uow.categories.get(category_id)
        if category is None:
            raise NotFound("Категорію не знайдено")
        return category

    def create_category(self, data: CategoryIn) -> RoomCategory:
        if self.uow.categories.get_by_code(data.code):
            raise Conflict("Категорія з таким кодом вже існує")
        category = self.uow.categories.add(RoomCategory(**data.model_dump()))
        self.uow.commit()
        return category

    def update_category(self, category_id: int, data: CategoryIn) -> RoomCategory:
        category = self._category(category_id)
        other = self.uow.categories.get_by_code(data.code)
        if other is not None and other.id != category_id:
            raise Conflict("Категорія з таким кодом вже існує")
        for key, value in data.model_dump().items():
            setattr(category, key, value)
        self.uow.commit()
        return category

    def delete_category(self, category_id: int) -> None:
        category = self._category(category_id)
        if self.uow.categories.rooms_count(category_id):
            raise Conflict("Неможливо видалити категорію: до неї належать номери")
        self.uow.categories.delete(category)
        self.uow.commit()

    # ------------------------------------------------------------ amenities
    def amenities(self) -> Sequence[Amenity]:
        return self.uow.amenities.list()

    def _amenity(self, amenity_id: int) -> Amenity:
        amenity = self.uow.amenities.get(amenity_id)
        if amenity is None:
            raise NotFound("Зручність не знайдено")
        return amenity

    def create_amenity(self, data: AmenityIn) -> Amenity:
        amenity = self.uow.amenities.add(Amenity(**data.model_dump()))
        self.uow.commit()
        return amenity

    def update_amenity(self, amenity_id: int, data: AmenityIn) -> Amenity:
        amenity = self._amenity(amenity_id)
        amenity.name, amenity.icon = data.name, data.icon
        self.uow.commit()
        return amenity

    def delete_amenity(self, amenity_id: int) -> None:
        amenity = self._amenity(amenity_id)
        for room in self.uow.rooms.list():
            if amenity in room.amenities:
                room.amenities.remove(amenity)
        self.uow.amenities.delete(amenity)
        self.uow.commit()

    # ------------------------------------------------------------- services
    def services(self) -> Sequence[Service]:
        return self.uow.services.list()

    def _service(self, service_id: int) -> Service:
        service = self.uow.services.get(service_id)
        if service is None:
            raise NotFound("Послугу не знайдено")
        return service

    def create_service(self, data: ServiceIn) -> Service:
        service = self.uow.services.add(Service(**data.model_dump()))
        self.uow.commit()
        return service

    def update_service(self, service_id: int, data: ServiceIn) -> Service:
        service = self._service(service_id)
        for key, value in data.model_dump().items():
            setattr(service, key, value)
        self.uow.commit()
        return service

    def delete_service(self, service_id: int) -> None:
        service = self._service(service_id)
        if self.uow.services.is_used(service_id):
            service.is_active = False  # keep history of ordered services
        else:
            self.uow.services.delete(service)
        self.uow.commit()
