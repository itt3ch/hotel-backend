from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_catalog_service
from app.domain.exceptions import ValidationFailed
from app.schemas.catalog import AmenityOut, BookedRange, CategoryOut, RoomFilterParams, RoomOut, ServiceOut
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/api", tags=["catalog"])


def parse_ids(raw: str | None) -> list[int]:
    if not raw:
        return []
    try:
        return [int(part) for part in raw.split(",") if part.strip()]
    except ValueError as exc:
        raise ValidationFailed("Параметр amenities має містити id через кому") from exc


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(catalog: CatalogService = Depends(get_catalog_service)):
    return catalog.categories()


@router.get("/amenities", response_model=list[AmenityOut])
def list_amenities(catalog: CatalogService = Depends(get_catalog_service)):
    return catalog.amenities()


@router.get("/services", response_model=list[ServiceOut])
def list_services(catalog: CatalogService = Depends(get_catalog_service)):
    return catalog.active_services()


@router.get("/rooms", response_model=list[RoomOut])
def list_rooms(
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    guests: int | None = Query(default=None, ge=1),
    amenities: str | None = Query(default=None, description="Comma separated amenity ids"),
    check_in: date | None = None,
    check_out: date | None = None,
    sort: Literal["price_asc", "price_desc", "capacity"] | None = None,
    catalog: CatalogService = Depends(get_catalog_service),
):
    params = RoomFilterParams(
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        guests=guests,
        amenities=parse_ids(amenities),
        check_in=check_in,
        check_out=check_out,
        sort=sort,
    )
    return catalog.search_rooms(params)


@router.get("/rooms/{room_id}", response_model=RoomOut)
def get_room(room_id: int, catalog: CatalogService = Depends(get_catalog_service)):
    return catalog.get_room(room_id)


@router.get("/rooms/{room_id}/booked-dates", response_model=list[BookedRange])
def booked_dates(room_id: int, catalog: CatalogService = Depends(get_catalog_service)):
    return [BookedRange(check_in=b.check_in, check_out=b.check_out) for b in catalog.booked_dates(room_id)]
