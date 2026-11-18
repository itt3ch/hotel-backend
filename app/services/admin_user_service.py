"""Administrator use cases for customers."""
from __future__ import annotations

from app.domain.exceptions import NotFound, ValidationFailed
from app.models import User
from app.repositories.unit_of_work import AbstractUnitOfWork
from app.schemas.user import AdminUserOut
from app.services.bonus_service import BonusService


class AdminUserService:
    def __init__(self, uow: AbstractUnitOfWork, bonuses: BonusService) -> None:
        self.uow = uow
        self.bonuses = bonuses

    def list_users(self, search: str | None) -> list[AdminUserOut]:
        stats = self.uow.bookings.user_stats()
        result = []
        for user in self.uow.users.search(search):
            count, spent = stats.get(user.id, (0, 0.0))
            out = AdminUserOut.model_validate(user)
            out.bookings_count, out.total_spent = count, spent
            result.append(out)
        return result

    def adjust_bonus(self, user_id: int, amount: int, description: str) -> User:
        if amount == 0:
            raise ValidationFailed("Сума коригування не може дорівнювати нулю")
        if self.uow.users.get(user_id) is None:
            raise NotFound("Користувача не знайдено")
        user = self.bonuses.adjust(user_id, amount, description)
        self.uow.commit()
        return user
