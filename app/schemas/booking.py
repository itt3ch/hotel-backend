from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.user import UserShort

BookingStatusLiteral = Literal["pending", "confirmed", "checked_in", "completed", "cancelled"]


class ServiceSelection(BaseModel):
    service_id: int
    quantity: int = Field(default=1, ge=1, le=100)


class BookingRequest(BaseModel):
    room_id: int
    check_in: date
    check_out: date
    guests: int = Field(default=1, ge=1, le=20)
    services: list[ServiceSelection] = []
    use_bonus: int = Field(default=0, ge=0)


class ExtendRequest(BaseModel):
    new_check_out: date


class AdminActionRequest(BaseModel):
    action: Literal["confirm", "check_in", "complete", "cancel"]


class PriceLineOut(BaseModel):
    label: str
    amount: float


class PriceQuoteOut(BaseModel):
    nights: int
    room_cost: float
    services_cost: float
    discount: float
    bonus_used: int
    total: float
    bonus_to_earn: int
    lines: list[PriceLineOut]


class BookingServiceOut(BaseModel):
    service_id: int
    name: str
    quantity: int
    unit_price: float
    total: float


class RoomShort(BaseModel):
    id: int
    number: str
    title: str
    category_name: str
    photo_url: str | None = None


class BookingOut(BaseModel):
    id: int
    room: RoomShort
    user: UserShort
    check_in: date
    check_out: date
    guests: int
    status: BookingStatusLiteral
    nights: int
    room_cost: float
    services_cost: float
    discount: float
    bonus_used: int
    total_price: float
    bonus_earned: int
    services: list[BookingServiceOut]
    created_at: datetime
    allowed_actions: list[str]
