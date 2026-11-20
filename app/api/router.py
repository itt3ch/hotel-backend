"""Aggregates all API routers."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routers import admin_catalog, admin_operations, admin_reports, auth, bookings, catalog, users

api_router = APIRouter()
for module in (auth, users, catalog, bookings, admin_catalog, admin_operations, admin_reports):
    api_router.include_router(module.router)
