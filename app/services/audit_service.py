"""Read access to the audit trail written by ``AuditLogObserver``."""
from __future__ import annotations

from collections.abc import Sequence

from app.models import AuditLog
from app.repositories.unit_of_work import AbstractUnitOfWork


class AuditService:
    def __init__(self, uow: AbstractUnitOfWork) -> None:
        self.uow = uow

    def latest(self, limit: int = 100) -> Sequence[AuditLog]:
        return self.uow.audit_log.latest(limit)
