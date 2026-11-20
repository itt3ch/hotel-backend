"""Unit of Work — one business transaction == one DB transaction.

Pattern (architectural): Unit of Work — groups the work of several repositories
into a single atomic commit/rollback; services receive the abstract
``AbstractUnitOfWork`` and never see the SQLAlchemy session directly.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from sqlalchemy.orm import Session, sessionmaker

from app.domain.reports.data import ReportDataSource
from app.repositories import interfaces as ports
from app.repositories import sqlalchemy as sa
from app.repositories.report_repository import SqlAlchemyReportDataSource


class AbstractUnitOfWork(ABC):
    users: ports.UserRepository
    categories: ports.CategoryRepository
    amenities: ports.AmenityRepository
    rooms: ports.RoomRepository
    services: ports.ServiceRepository
    bookings: ports.BookingRepository
    bonus_transactions: ports.BonusTransactionRepository
    audit_log: ports.AuditLogRepository
    settings: ports.SettingsRepository
    reports: ReportDataSource

    def __enter__(self) -> "AbstractUnitOfWork":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc_type is not None:
            self.rollback()

    @abstractmethod
    def commit(self) -> None: ...

    @abstractmethod
    def rollback(self) -> None: ...

    @abstractmethod
    def flush(self) -> None: ...

    @abstractmethod
    def refresh(self, entity: object) -> None: ...


class SqlAlchemyUnitOfWork(AbstractUnitOfWork):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self.session: Session | None = None

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        self.session = self._session_factory()
        self.users = sa.SqlAlchemyUserRepository(self.session)
        self.categories = sa.SqlAlchemyCategoryRepository(self.session)
        self.amenities = sa.SqlAlchemyAmenityRepository(self.session)
        self.rooms = sa.SqlAlchemyRoomRepository(self.session)
        self.services = sa.SqlAlchemyServiceRepository(self.session)
        self.bookings = sa.SqlAlchemyBookingRepository(self.session)
        self.bonus_transactions = sa.SqlAlchemyBonusTransactionRepository(self.session)
        self.audit_log = sa.SqlAlchemyAuditLogRepository(self.session)
        self.settings = sa.SqlAlchemySettingsRepository(self.session)
        self.reports = SqlAlchemyReportDataSource(self.session)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        super().__exit__(exc_type, exc, tb)
        assert self.session is not None
        self.session.close()

    def commit(self) -> None:
        assert self.session is not None
        self.session.commit()

    def rollback(self) -> None:
        assert self.session is not None
        self.session.rollback()

    def flush(self) -> None:
        assert self.session is not None
        self.session.flush()

    def refresh(self, entity: object) -> None:
        assert self.session is not None
        self.session.refresh(entity)
