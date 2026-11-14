"""Translates catalog query parameters into a Composite specification tree."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date

from app.domain.catalog.specifications import (
    ActiveRoom,
    AndSpecification,
    AvailableRoom,
    HasAllAmenities,
    InCategory,
    MinCapacity,
    PriceRange,
    RoomSpecification,
)
from app.domain.exceptions import ValidationFailed


class RoomFilterBuilder:
    """Collects criteria and returns one composite ``RoomSpecification``."""

    def __init__(self) -> None:
        self._root = AndSpecification([ActiveRoom()])

    def category(self, category_id: int | None) -> "RoomFilterBuilder":
        if category_id is not None:
            self._root.add(InCategory(category_id))
        return self

    def price(self, min_price: float | None, max_price: float | None) -> "RoomFilterBuilder":
        if min_price is not None or max_price is not None:
            self._root.add(PriceRange(min_price, max_price))
        return self

    def guests(self, guests: int | None) -> "RoomFilterBuilder":
        if guests:
            self._root.add(MinCapacity(guests))
        return self

    def amenities(self, amenity_ids: list[int]) -> "RoomFilterBuilder":
        if amenity_ids:
            self._root.add(HasAllAmenities(amenity_ids))
        return self

    def available(
        self, check_in: date | None, check_out: date | None, busy_lookup: Callable[[date, date], set[int]]
    ) -> "RoomFilterBuilder":
        if check_in and check_out:
            if check_out <= check_in:
                raise ValidationFailed("Дата виїзду має бути пізніше за дату заїзду")
            self._root.add(AvailableRoom(busy_lookup(check_in, check_out)))
        return self

    def build(self) -> RoomSpecification:
        return self._root


SORTERS: dict[str, tuple[Callable, bool]] = {
    "price_asc": (lambda r: (r.price_per_night, r.number), False),
    "price_desc": (lambda r: (r.price_per_night, r.number), True),
    "capacity": (lambda r: (r.capacity, r.price_per_night), False),
}
