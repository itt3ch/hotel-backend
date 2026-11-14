"""Aggregates all API routers."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routers import auth, users

api_router = APIRouter()
for module in (auth, users):
    api_router.include_router(module.router)
