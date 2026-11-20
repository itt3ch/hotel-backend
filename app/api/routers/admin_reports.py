"""Admin: dashboard and analytical reports."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_dashboard_service, get_report_service, require_admin
from app.schemas.admin import (
    CategoryPopularityOut,
    DashboardOut,
    OccupancyReportOut,
    RegularCustomersOut,
    RevenueReportOut,
)
from app.services.report_service import DashboardService, ReportService

router = APIRouter(prefix="/api/admin", tags=["admin: reports"], dependencies=[Depends(require_admin)])


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(svc: DashboardService = Depends(get_dashboard_service)):
    return svc.summary()


@router.get("/reports/occupancy", response_model=OccupancyReportOut)
def occupancy(
    date_from: date | None = None, date_to: date | None = None, svc: ReportService = Depends(get_report_service)
):
    return svc.generate("occupancy", date_from=date_from, date_to=date_to)


@router.get("/reports/revenue", response_model=RevenueReportOut)
def revenue(year: int | None = None, svc: ReportService = Depends(get_report_service)):
    return svc.generate("revenue", year=year)


@router.get("/reports/category-popularity", response_model=CategoryPopularityOut)
def category_popularity(
    date_from: date | None = None, date_to: date | None = None, svc: ReportService = Depends(get_report_service)
):
    return svc.generate("category-popularity", date_from=date_from, date_to=date_to)


@router.get("/reports/regular-customers", response_model=RegularCustomersOut)
def regular_customers(min_bookings: int | None = Query(default=None, ge=1), svc: ReportService = Depends(get_report_service)):
    return svc.generate("regular-customers", min_bookings=min_bookings)
