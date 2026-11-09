from __future__ import annotations

from sqlalchemy import Boolean, Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.enums import PricingType, ServiceCategory


class Service(Base):
    """Additional hotel service (meals, transfer, SPA...)."""

    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(16), default=ServiceCategory.OTHER.value)
    price: Mapped[float] = mapped_column(Float)
    pricing_type: Mapped[str] = mapped_column(String(32), default=PricingType.PER_STAY.value)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
