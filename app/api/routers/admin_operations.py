"""Admin: bookings, customers, settings, audit log."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from app.core.deps import (
    get_admin_user_service,
    get_audit_service,
    get_booking_facade,
    get_settings_service,
    require_admin,
)
from app.models import User
from app.schemas.admin import AuditLogOut, SettingsOut
from app.schemas.booking import AdminActionRequest, BookingOut, BookingStatusLiteral
from app.schemas.user import AdminUserOut, BonusAdjustIn, UserOut
from app.services.admin_user_service import AdminUserService
from app.services.audit_service import AuditService
from app.services.booking_facade import BookingFacade
from app.services.settings_service import SettingsService

router = APIRouter(prefix="/api/admin", tags=["admin: operations"], dependencies=[Depends(require_admin)])


@router.get("/bookings", response_model=list[BookingOut])
def list_bookings(
    status: BookingStatusLiteral | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = Query(default=None, max_length=100),
    facade: BookingFacade = Depends(get_booking_facade),
):
    return [facade.present(b, admin_view=True) for b in facade.search(status, date_from, date_to, search)]


@router.post("/bookings/{booking_id}/action", response_model=BookingOut)
def booking_action(
    booking_id: int,
    body: AdminActionRequest,
    admin: User = Depends(require_admin),
    facade: BookingFacade = Depends(get_booking_facade),
):
    return facade.present(facade.admin_action(booking_id, body.action, admin), admin_view=True)


@router.get("/users", response_model=list[AdminUserOut])
def list_users(search: str | None = None, svc: AdminUserService = Depends(get_admin_user_service)):
    return svc.list_users(search)


@router.put("/users/{user_id}/bonus", response_model=UserOut)
def adjust_bonus(user_id: int, body: BonusAdjustIn, svc: AdminUserService = Depends(get_admin_user_service)):
    return svc.adjust_bonus(user_id, body.amount, body.description)


@router.get("/settings", response_model=SettingsOut)
def get_settings(svc: SettingsService = Depends(get_settings_service)):
    return svc.current()


@router.put("/settings", response_model=SettingsOut)
def update_settings(body: SettingsOut, svc: SettingsService = Depends(get_settings_service)):
    return svc.update(body.model_dump())


@router.get("/audit-log", response_model=list[AuditLogOut])
def audit_log(limit: int = Query(default=100, ge=1, le=1000), svc: AuditService = Depends(get_audit_service)):
    return svc.latest(limit)
