from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_auth_service, get_current_user
from app.models import User
from app.schemas.user import LoginIn, RegisterIn, TokenOut, UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut)
def register(body: RegisterIn, auth: AuthService = Depends(get_auth_service)) -> TokenOut:
    token, user = auth.register(body.email, body.password, body.full_name, body.phone)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, auth: AuthService = Depends(get_auth_service)) -> TokenOut:
    token, user = auth.login(body.email, body.password)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
