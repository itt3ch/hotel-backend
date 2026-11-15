"""Business settings (bonus %, discounts, markups) editable by the administrator."""
from __future__ import annotations

from app.domain.policy import HotelPolicy
from app.models import HotelSettings
from app.repositories.unit_of_work import AbstractUnitOfWork


class SettingsService:
    def __init__(self, uow: AbstractUnitOfWork) -> None:
        self.uow = uow

    def current(self) -> HotelSettings:
        return self.uow.settings.get()

    def policy(self) -> HotelPolicy:
        return HotelPolicy.from_object(self.current())

    def update(self, values: dict) -> HotelSettings:
        settings = self.current()
        for key, value in values.items():
            if key in HotelPolicy.__dataclass_fields__:
                setattr(settings, key, value)
        self.uow.commit()
        return settings
