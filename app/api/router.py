"""Aggregates all API routers."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routers import auth, catalog, users

api_router = APIRouter()
for module in (auth, users, catalog):
    api_router.include_router(module.router)
