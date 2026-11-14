"""Bonus account operations (single place that changes balances + writes the ledger)."""
from __future__ import annotations

from app.domain.enums import BonusTransactionType
from app.domain.exceptions import NotFound, ValidationFailed
from app.models import BonusTransaction, User
from app.repositories.unit_of_work import AbstractUnitOfWork


class BonusService:
    """GRASP Pure Fabrication / High Cohesion: all bonus-ledger logic in one class."""

    def __init__(self, uow: AbstractUnitOfWork) -> None:
        self.uow = uow

    def _user(self, user_id: int) -> User:
        user = self.uow.users.get(user_id)
        if user is None:
            raise NotFound("Користувача не знайдено")
        return user

    def post(
        self, user_id: int, amount: int, tx_type: BonusTransactionType, description: str, booking_id: int | None = None
    ) -> BonusTransaction | None:
        if amount == 0:
            return None
        user = self._user(user_id)
        try:
            user.change_bonus_balance(amount)
        except ValueError as exc:
            raise ValidationFailed("Недостатньо бонусів на рахунку") from exc
        tx = BonusTransaction(
            user_id=user.id, booking_id=booking_id, amount=amount, type=tx_type.value, description=description
        )
        return self.uow.bonus_transactions.add(tx)

    def earn(self, user_id: int, amount: int, booking_id: int, description: str) -> None:
        self.post(user_id, abs(amount), BonusTransactionType.EARN, description, booking_id)

    def spend(self, user_id: int, amount: int, booking_id: int, description: str) -> None:
        self.post(user_id, -abs(amount), BonusTransactionType.SPEND, description, booking_id)

    def refund(self, user_id: int, amount: int, booking_id: int, description: str) -> None:
        self.post(user_id, abs(amount), BonusTransactionType.REFUND, description, booking_id)

    def adjust(self, user_id: int, amount: int, description: str) -> User:
        self.post(user_id, amount, BonusTransactionType.ADJUST, description or "Коригування адміністратором")
        return self._user(user_id)

    def history(self, user_id: int) -> tuple[int, list[BonusTransaction]]:
        user = self._user(user_id)
        return user.bonus_balance, list(self.uow.bonus_transactions.list_for_user(user_id))
