"""Dependency-injection wiring (composition root) built on FastAPI ``Depends``.

Routers ask for ready-made services; this module decides which concrete
implementations (repositories, strategies, observers) are plugged in.
GRASP Indirection / Low Coupling: routers never construct their collaborators.
"""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.clock import Clock, SystemClock
from app.core.config import Settings
from app.core.security import PasswordHasher, TokenService
from app.domain.exceptions import Forbidden, Unauthorized
from app.domain.reports.factory import ReportFactory
from app.models import User
from app.repositories.unit_of_work import AbstractUnitOfWork, SqlAlchemyUnitOfWork
from app.services.admin_catalog_service import AdminCatalogService
from app.services.admin_user_service import AdminUserService
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService, ProfileService
from app.services.bonus_service import BonusService
from app.services.booking_facade import BookingFacade
from app.services.catalog_service import CatalogService
from app.services.observers import build_event_publisher
from app.services.report_service import DashboardService, ReportService
from app.services.settings_service import SettingsService
from app.services.storage import FileStorage, LocalFileStorage

bearer_scheme = HTTPBearer(auto_error=False)


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_clock() -> Clock:
    return SystemClock()


def get_uow(request: Request) -> Iterator[AbstractUnitOfWork]:
    with SqlAlchemyUnitOfWork(request.app.state.database.session_factory) as uow:
        yield uow


def get_password_hasher(settings: Settings = Depends(get_app_settings)) -> PasswordHasher:
    return PasswordHasher(settings.password_hash_iterations)


def get_token_service(settings: Settings = Depends(get_app_settings)) -> TokenService:
    return TokenService(settings.jwt_secret, settings.jwt_algorithm, settings.access_token_expire_minutes)


def get_auth_service(
    uow: AbstractUnitOfWork = Depends(get_uow),
    hasher: PasswordHasher = Depends(get_password_hasher),
    tokens: TokenService = Depends(get_token_service),
) -> AuthService:
    return AuthService(uow, hasher, tokens)


def get_profile_service(uow: AbstractUnitOfWork = Depends(get_uow)) -> ProfileService:
    return ProfileService(uow)


def get_bonus_service(uow: AbstractUnitOfWork = Depends(get_uow)) -> BonusService:
    return BonusService(uow)


def get_catalog_service(
    uow: AbstractUnitOfWork = Depends(get_uow), clock: Clock = Depends(get_clock)
) -> CatalogService:
    return CatalogService(uow, clock)


def get_file_storage(settings: Settings = Depends(get_app_settings)) -> FileStorage:
    return LocalFileStorage(
        settings.upload_dir, f"/static/{settings.upload_subdir}", settings.max_upload_mb * 1024 * 1024
    )


def get_admin_catalog_service(
    uow: AbstractUnitOfWork = Depends(get_uow), storage: FileStorage = Depends(get_file_storage)
) -> AdminCatalogService:
    return AdminCatalogService(uow, storage)


def get_admin_user_service(
    uow: AbstractUnitOfWork = Depends(get_uow), bonuses: BonusService = Depends(get_bonus_service)
) -> AdminUserService:
    return AdminUserService(uow, bonuses)


def get_audit_service(uow: AbstractUnitOfWork = Depends(get_uow)) -> AuditService:
    return AuditService(uow)


def get_report_factory() -> ReportFactory:
    return ReportFactory()


def get_report_service(
    uow: AbstractUnitOfWork = Depends(get_uow),
    factory: ReportFactory = Depends(get_report_factory),
    clock: Clock = Depends(get_clock),
) -> ReportService:
    return ReportService(uow.reports, factory, clock)


def get_dashboard_service(
    uow: AbstractUnitOfWork = Depends(get_uow),
    reports: ReportService = Depends(get_report_service),
    clock: Clock = Depends(get_clock),
) -> DashboardService:
    return DashboardService(uow, reports, clock)


def get_settings_service(uow: AbstractUnitOfWork = Depends(get_uow)) -> SettingsService:
    return SettingsService(uow)


def get_booking_facade(
    uow: AbstractUnitOfWork = Depends(get_uow),
    clock: Clock = Depends(get_clock),
    settings: Settings = Depends(get_app_settings),
) -> BookingFacade:
    return BookingFacade(uow, build_event_publisher(uow), clock, check_in_hour=settings.check_in_hour)


# ---- authentication ------------------------------------------------------
def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth: AuthService = Depends(get_auth_service),
) -> User | None:
    if credentials is None:
        return None
    return auth.user_from_token(credentials.credentials)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth: AuthService = Depends(get_auth_service),
) -> User:
    if credentials is None:
        raise Unauthorized("Потрібна авторизація")
    user = auth.user_from_token(credentials.credentials)
    if user is None:
        raise Unauthorized("Недійсний або прострочений токен")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise Forbidden("Доступ лише для адміністратора")
    return user
