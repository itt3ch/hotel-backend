from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    bonus_earn_percent: float = Field(ge=0, le=100)
    max_bonus_payment_percent: float = Field(ge=0, le=100)
    long_stay_min_nights: int = Field(ge=1, le=365)
    long_stay_discount_percent: float = Field(ge=0, le=100)
    weekend_markup_percent: float = Field(ge=0, le=500)
    free_cancellation_hours: int = Field(ge=0, le=24 * 60)


class DashboardOut(BaseModel):
    rooms_total: int
    rooms_occupied_today: int
    occupancy_today_percent: float
    bookings_pending: int
    bookings_active: int
    revenue_current_month: float
    clients_total: int


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event: str
    booking_id: int | None
    actor_id: int | None
    message: str
    created_at: datetime


# ---------------------------------------------------------------- reports
class OccupancyCategoryRow(BaseModel):
    category: str
    rooms: int
    booked_nights: int
    available_nights: int
    occupancy_percent: float


class OccupancyRoomRow(BaseModel):
    room_id: int
    room_number: str
    category: str
    booked_nights: int
    occupancy_percent: float


class OccupancyDay(BaseModel):
    date: date
    occupied: int
    total: int


class OccupancyReportOut(BaseModel):
    date_from: date
    date_to: date
    total_rooms: int
    occupancy_percent: float
    by_category: list[OccupancyCategoryRow]
    by_room: list[OccupancyRoomRow]
    daily: list[OccupancyDay]


class RevenueMonth(BaseModel):
    month: int
    label: str
    revenue: float
    bookings: int


class RevenueReportOut(BaseModel):
    year: int
    total: float
    bookings: int
    average_check: float
    months: list[RevenueMonth]


class CategoryPopularityRow(BaseModel):
    category: str
    bookings: int
    nights: int
    revenue: float
    share_percent: float


class CategoryPopularityOut(BaseModel):
    items: list[CategoryPopularityRow]


class RegularCustomerRow(BaseModel):
    user_id: int
    full_name: str
    email: str
    phone: str | None
    bookings: int
    nights: int
    total_spent: float
    bonus_balance: int
    last_stay: date | None


class RegularCustomersOut(BaseModel):
    items: list[RegularCustomerRow]


ReportType = Literal["occupancy", "revenue", "category-popularity", "regular-customers"]
