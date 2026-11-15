"""Aggregates all API routers."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routers import auth, bookings, catalog, users

api_router = APIRouter()
for module in (auth, users, catalog, bookings):
    api_router.include_router(module.router)
