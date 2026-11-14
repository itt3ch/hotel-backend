from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_bonus_service, get_current_user, get_profile_service
from app.models import User
from app.schemas.user import BonusesOut, BonusTransactionOut, ProfileUpdateIn, UserOut
from app.services.auth_service import ProfileService
from app.services.bonus_service import BonusService

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me/bonuses", response_model=BonusesOut)
def my_bonuses(user: User = Depends(get_current_user), bonuses: BonusService = Depends(get_bonus_service)) -> BonusesOut:
    balance, transactions = bonuses.history(user.id)
    return BonusesOut(balance=balance, transactions=[BonusTransactionOut.model_validate(t) for t in transactions])


@router.put("/me", response_model=UserOut)
def update_me(
    body: ProfileUpdateIn,
    user: User = Depends(get_current_user),
    profiles: ProfileService = Depends(get_profile_service),
) -> User:
    return profiles.update(user, body.full_name, body.phone)
