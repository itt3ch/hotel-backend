"""Authentication & profile use cases."""
from __future__ import annotations

from app.core.security import PasswordHasher, TokenService
from app.domain.enums import UserRole
from app.domain.exceptions import Conflict, Unauthorized
from app.models import User
from app.repositories.unit_of_work import AbstractUnitOfWork


class AuthService:
    def __init__(self, uow: AbstractUnitOfWork, hasher: PasswordHasher, tokens: TokenService) -> None:
        self.uow = uow
        self.hasher = hasher
        self.tokens = tokens

    def register(self, email: str, password: str, full_name: str, phone: str | None) -> tuple[str, User]:
        if self.uow.users.get_by_email(email):
            raise Conflict("Користувач з таким email вже існує")
        user = User(
            email=email.lower(),
            password_hash=self.hasher.hash(password),
            full_name=full_name.strip(),
            phone=phone,
            role=UserRole.CLIENT.value,
            bonus_balance=0,
        )
        self.uow.users.add(user)
        self.uow.commit()
        return self.tokens.create(user.id, user.role), user

    def login(self, email: str, password: str) -> tuple[str, User]:
        user = self.uow.users.get_by_email(email.strip())
        if user is None or not self.hasher.verify(password, user.password_hash):
            raise Unauthorized("Невірний email або пароль")
        return self.tokens.create(user.id, user.role), user

    def user_from_token(self, token: str) -> User | None:
        user_id = self.tokens.decode_user_id(token)
        return self.uow.users.get(user_id) if user_id is not None else None


class ProfileService:
    def __init__(self, uow: AbstractUnitOfWork) -> None:
        self.uow = uow

    def update(self, user: User, full_name: str | None, phone: str | None) -> User:
        if full_name is not None:
            user.full_name = full_name.strip()
        if phone is not None:
            user.phone = phone.strip() or None
        self.uow.commit()
        return user
