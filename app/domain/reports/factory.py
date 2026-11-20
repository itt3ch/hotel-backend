"""Report creation.

Pattern: Factory Method — ``ReportFactory.create(report_type, source)`` is the
single place that decides which ``BaseReport`` subclass to instantiate. Callers
(``ReportService``) work with the ``BaseReport`` abstraction only; new reports
are added by registering a class, without touching callers (OCP).
"""
from __future__ import annotations

from app.domain.exceptions import NotFound
from app.domain.reports.base import BaseReport
from app.domain.reports.data import ReportDataSource
from app.domain.reports.reports import (
    CategoryPopularityReport,
    OccupancyReport,
    RegularCustomersReport,
    RevenueReport,
)


class ReportFactory:
    """Pattern: Factory Method — creator of report products."""

    def __init__(self) -> None:
        self._registry: dict[str, type[BaseReport]] = {}
        for report_cls in (OccupancyReport, RevenueReport, CategoryPopularityReport, RegularCustomersReport):
            self.register(report_cls)

    def register(self, report_cls: type[BaseReport]) -> None:
        self._registry[report_cls.code] = report_cls

    @property
    def available(self) -> list[str]:
        return list(self._registry)

    def create(self, report_type: str, source: ReportDataSource) -> BaseReport:
        try:
            report_cls = self._registry[report_type]
        except KeyError as exc:
            raise NotFound(f"Невідомий тип звіту: {report_type}") from exc
        return report_cls(source)
