"""Report skeleton.

Pattern: Template Method — ``BaseReport.generate()`` fixes the algorithm
``validate params → collect data → aggregate → format`` once; concrete reports
override only the steps that differ. Hooks (``validate``/``format``) have
sensible defaults, the core steps are abstract.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.domain.reports.data import ReportDataSource, ReportParams


class BaseReport(ABC):
    """Pattern: Template Method — abstract class."""

    code: str = ""
    title: str = ""

    def __init__(self, source: ReportDataSource) -> None:
        self.source = source

    def generate(self, params: ReportParams) -> dict[str, Any]:
        """The template method — do not override."""
        params = self.validate(params)
        data = self.collect(params)
        aggregated = self.aggregate(data, params)
        return self.format(aggregated, params)

    # -- steps ---------------------------------------------------------
    def validate(self, params: ReportParams) -> ReportParams:
        """Hook: normalise/validate parameters (fill defaults)."""
        return params

    @abstractmethod
    def collect(self, params: ReportParams) -> Any: ...

    @abstractmethod
    def aggregate(self, data: Any, params: ReportParams) -> dict[str, Any]: ...

    def format(self, aggregated: dict[str, Any], params: ReportParams) -> dict[str, Any]:
        """Hook: final presentation tweaks (rounding etc.)."""
        return aggregated


def percent(part: float, whole: float) -> float:
    return round(part * 100 / whole, 1) if whole else 0.0
