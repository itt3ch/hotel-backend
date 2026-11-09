from __future__ import annotations

from sqlalchemy import Float, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class HotelSettings(Base):
    """Business settings editable by the administrator (single row, id=1)."""

    __tablename__ = "hotel_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    bonus_earn_percent: Mapped[float] = mapped_column(Float, default=5)
    max_bonus_payment_percent: Mapped[float] = mapped_column(Float, default=30)
    long_stay_min_nights: Mapped[int] = mapped_column(Integer, default=7)
    long_stay_discount_percent: Mapped[float] = mapped_column(Float, default=10)
    weekend_markup_percent: Mapped[float] = mapped_column(Float, default=15)
    free_cancellation_hours: Mapped[int] = mapped_column(Integer, default=24)
