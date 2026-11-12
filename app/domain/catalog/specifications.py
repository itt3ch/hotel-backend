"""Room catalog filters.

Pattern: Composite (+ Specification) — every filter criterion is a
``RoomSpecification`` leaf; ``AndSpecification`` / ``OrSpecification`` /
``NotSpecification`` are composites that treat a tree of criteria exactly like a
single criterion. ``RoomFilterBuilder`` turns query params into such a tree.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import Protocol


class RoomLike(Protocol):
    id: int
    price_per_night: float
    capacity: int
    category_id: int
    is_active: bool

    @property
    def amenity_ids(self) -> set[int]: ...


class RoomSpecification(ABC):
    """Pattern: Composite — Component interface."""

    @abstractmethod
    def is_satisfied_by(self, room: RoomLike) -> bool: ...

    def __and__(self, other: "RoomSpecification") -> "AndSpecification":
        return AndSpecification([self, other])

    def __or__(self, other: "RoomSpecification") -> "OrSpecification":
        return OrSpecification([self, other])

    def __invert__(self) -> "NotSpecification":
        return NotSpecification(self)

    def filter(self, rooms: Iterable[RoomLike]) -> list:
        return [room for room in rooms if self.is_satisfied_by(room)]


# ---- leaves -------------------------------------------------------------
class AnyRoom(RoomSpecification):
    def is_satisfied_by(self, room: RoomLike) -> bool:
        return True


class ActiveRoom(RoomSpecification):
    def is_satisfied_by(self, room: RoomLike) -> bool:
        return bool(room.is_active)


class PriceRange(RoomSpecification):
    def __init__(self, min_price: float | None = None, max_price: float | None = None) -> None:
        self.min_price, self.max_price = min_price, max_price

    def is_satisfied_by(self, room: RoomLike) -> bool:
        if self.min_price is not None and room.price_per_night < self.min_price:
            return False
        if self.max_price is not None and room.price_per_night > self.max_price:
            return False
        return True


class MinCapacity(RoomSpecification):
    def __init__(self, guests: int) -> None:
        self.guests = guests

    def is_satisfied_by(self, room: RoomLike) -> bool:
        return room.capacity >= self.guests


class InCategory(RoomSpecification):
    def __init__(self, category_id: int) -> None:
        self.category_id = category_id

    def is_satisfied_by(self, room: RoomLike) -> bool:
        return room.category_id == self.category_id


class HasAllAmenities(RoomSpecification):
    def __init__(self, amenity_ids: Iterable[int]) -> None:
        self.amenity_ids = set(amenity_ids)

    def is_satisfied_by(self, room: RoomLike) -> bool:
        return self.amenity_ids.issubset(room.amenity_ids)


class AvailableRoom(RoomSpecification):
    """Room is not in the set of rooms busy for the requested period."""

    def __init__(self, busy_room_ids: set[int]) -> None:
        self.busy_room_ids = busy_room_ids

    def is_satisfied_by(self, room: RoomLike) -> bool:
        return room.id not in self.busy_room_ids


# ---- composites ---------------------------------------------------------
class AndSpecification(RoomSpecification):
    """Pattern: Composite — satisfied when all children are satisfied."""

    def __init__(self, children: list[RoomSpecification] | None = None) -> None:
        self.children: list[RoomSpecification] = []
        for child in children or []:
            self.add(child)

    def add(self, spec: RoomSpecification) -> "AndSpecification":
        if isinstance(spec, AndSpecification):
            self.children.extend(spec.children)
        else:
            self.children.append(spec)
        return self

    def is_satisfied_by(self, room: RoomLike) -> bool:
        return all(child.is_satisfied_by(room) for child in self.children)


class OrSpecification(RoomSpecification):
    def __init__(self, children: list[RoomSpecification]) -> None:
        self.children = children

    def is_satisfied_by(self, room: RoomLike) -> bool:
        return any(child.is_satisfied_by(room) for child in self.children)


class NotSpecification(RoomSpecification):
    def __init__(self, inner: RoomSpecification) -> None:
        self.inner = inner

    def is_satisfied_by(self, room: RoomLike) -> bool:
        return not self.inner.is_satisfied_by(room)
