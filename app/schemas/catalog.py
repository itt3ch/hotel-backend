from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ServiceCategoryLiteral = Literal["meal", "transfer", "spa", "other"]
PricingTypeLiteral = Literal["per_stay", "per_night", "per_person_night"]


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str


class CategoryIn(BaseModel):
    code: str = Field(min_length=2, max_length=32, pattern=r"^[a-z0-9_\-]+$")
    name: str = Field(min_length=1, max_length=100)
    description: str = ""


class AmenityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    icon: str


class AmenityIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    icon: str = Field(default="", max_length=32)


class PhotoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str


class PhotoUrlIn(BaseModel):
    url: str = Field(min_length=5, max_length=500)


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    title: str
    description: str
    category: CategoryOut
    price_per_night: float
    capacity: int
    floor: int
    area: float
    is_active: bool
    amenities: list[AmenityOut]
    photos: list[PhotoOut]


class RoomIn(BaseModel):
    number: str = Field(min_length=1, max_length=16)
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    category_id: int
    price_per_night: float = Field(gt=0)
    capacity: int = Field(ge=1, le=20)
    floor: int = 1
    area: float = Field(default=0, ge=0)
    is_active: bool = True
    amenity_ids: list[int] = []


class BookedRange(BaseModel):
    check_in: date
    check_out: date


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    category: ServiceCategoryLiteral
    price: float
    pricing_type: PricingTypeLiteral
    is_active: bool


class ServiceIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category: ServiceCategoryLiteral = "other"
    price: float = Field(ge=0)
    pricing_type: PricingTypeLiteral = "per_stay"
    is_active: bool = True


class RoomFilterParams(BaseModel):
    category_id: int | None = None
    min_price: float | None = None
    max_price: float | None = None
    guests: int | None = None
    amenities: list[int] = []
    check_in: date | None = None
    check_out: date | None = None
    sort: Literal["price_asc", "price_desc", "capacity"] | None = None
