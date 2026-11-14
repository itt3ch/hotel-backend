from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    phone: str | None = None
    role: Literal["client", "admin"]
    bonus_balance: int
    created_at: datetime


class AdminUserOut(UserOut):
    bookings_count: int = 0
    total_spent: float = 0


class UserShort(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=2, max_length=255)
    phone: str | None = Field(default=None, max_length=32)


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class ProfileUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    phone: str | None = Field(default=None, max_length=32)


class BonusTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: int
    type: Literal["earn", "spend", "refund", "adjust"]
    description: str
    created_at: datetime


class BonusesOut(BaseModel):
    balance: int
    transactions: list[BonusTransactionOut]


class BonusAdjustIn(BaseModel):
    amount: int
    description: str = Field(default="Коригування адміністратором", max_length=300)
