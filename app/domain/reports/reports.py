"""Concrete reports (Template Method subclasses)."""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from app.domain.enums import BookingStatus, REVENUE_BOOKING_STATUSES
from app.domain.exceptions import ValidationFailed
from app.domain.reports.base import BaseReport, percent
from app.domain.reports.data import BookingRecord, ReportParams
from app.domain.utils import UA_MONTHS, money

NON_CANCELLED = (
    BookingStatus.PENDING.value,
    BookingStatus.CONFIRMED.value,
    BookingStatus.CHECKED_IN.value,
    BookingStatus.COMPLETED.value,
)


def _validate_range(params: ReportParams, default_to_month: bool) -> ReportParams:
    date_from, date_to = params.date_from, params.date_to
    if default_to_month:
        first = params.today.replace(day=1)
        last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
        date_from = date_from or first
        date_to = date_to or last
    if date_from and date_to and date_from > date_to:
        raise ValidationFailed("Початкова дата періоду має бути не пізніше кінцевої")
    if date_from and date_to and (date_to - date_from).days > 366 * 2:
        raise ValidationFailed("Період звіту не може перевищувати 2 роки")
    return ReportParams(params.today, date_from, date_to, params.year, params.min_bookings)


def _nights_in_range(b: BookingRecord, date_from: date, date_to: date) -> int:
    start = max(b.check_in, date_from)
    end = min(b.check_out, date_to + timedelta(days=1))
    return max((end - start).days, 0)


class OccupancyReport(BaseReport):
    code = "occupancy"
    title = "Завантаженість номерів"

    def validate(self, params: ReportParams) -> ReportParams:
        return _validate_range(params, default_to_month=True)

    def collect(self, params: ReportParams) -> Any:
        bookings = self.source.bookings(NON_CANCELLED, params.date_from, params.date_to)
        booked_room_ids = {b.room_id for b in bookings}
        rooms = [r for r in self.source.rooms() if r.is_active or r.id in booked_room_ids]
        return rooms, bookings

    def aggregate(self, data: Any, params: ReportParams) -> dict[str, Any]:
        rooms, bookings = data
        assert params.date_from and params.date_to
        days = (params.date_to - params.date_from).days + 1
        booked_by_room: dict[int, int] = defaultdict(int)
        occupied_by_day: dict[date, set[int]] = defaultdict(set)
        for b in bookings:
            booked_by_room[b.room_id] += _nights_in_range(b, params.date_from, params.date_to)
            day = max(b.check_in, params.date_from)
            while day < b.check_out and day <= params.date_to:
                occupied_by_day[day].add(b.room_id)
                day += timedelta(days=1)

        by_category: dict[str, dict[str, int]] = defaultdict(lambda: {"rooms": 0, "booked_nights": 0})
        by_room = []
        for room in sorted(rooms, key=lambda r: r.number):
            booked = booked_by_room.get(room.id, 0)
            by_category[room.category]["rooms"] += 1
            by_category[room.category]["booked_nights"] += booked
            by_room.append(
                {
                    "room_id": room.id,
                    "room_number": room.number,
                    "category": room.category,
                    "booked_nights": booked,
                    "occupancy_percent": percent(booked, days),
                }
            )
        categories = [
            {
                "category": name,
                "rooms": row["rooms"],
                "booked_nights": row["booked_nights"],
                "available_nights": row["rooms"] * days,
                "occupancy_percent": percent(row["booked_nights"], row["rooms"] * days),
            }
            for name, row in by_category.items()
        ]
        daily = []
        for i in range(days):
            day = params.date_from + timedelta(days=i)
            daily.append({"date": day, "occupied": len(occupied_by_day.get(day, ())), "total": len(rooms)})
        total_booked = sum(booked_by_room.get(r.id, 0) for r in rooms)
        return {
            "date_from": params.date_from,
            "date_to": params.date_to,
            "total_rooms": len(rooms),
            "occupancy_percent": percent(total_booked, len(rooms) * days),
            "by_category": sorted(categories, key=lambda c: c["category"]),
            "by_room": by_room,
            "daily": daily,
        }


class RevenueReport(BaseReport):
    code = "revenue"
    title = "Дохід по місяцях"

    def validate(self, params: ReportParams) -> ReportParams:
        year = params.year or params.today.year
        if not 2000 <= year <= 2100:
            raise ValidationFailed("Некоректний рік")
        return ReportParams(params.today, date(year, 1, 1), date(year, 12, 31), year, None)

    def collect(self, params: ReportParams) -> list[BookingRecord]:
        return [
            b
            for b in self.source.bookings(REVENUE_BOOKING_STATUSES, params.date_from, params.date_to)
            if b.check_in.year == params.year
        ]

    def aggregate(self, data: list[BookingRecord], params: ReportParams) -> dict[str, Any]:
        months = [{"month": m, "label": UA_MONTHS[m - 1], "revenue": 0.0, "bookings": 0} for m in range(1, 13)]
        for b in data:
            row = months[b.check_in.month - 1]
            row["revenue"] += b.total_price
            row["bookings"] += 1
        total = sum(b.total_price for b in data)
        return {
            "year": params.year,
            "total": total,
            "bookings": len(data),
            "average_check": total / len(data) if data else 0.0,
            "months": months,
        }

    def format(self, aggregated: dict[str, Any], params: ReportParams) -> dict[str, Any]:
        aggregated["total"] = money(aggregated["total"])
        aggregated["average_check"] = money(aggregated["average_check"])
        for row in aggregated["months"]:
            row["revenue"] = money(row["revenue"])
        return aggregated


class CategoryPopularityReport(BaseReport):
    code = "category-popularity"
    title = "Популярність категорій номерів"

    def validate(self, params: ReportParams) -> ReportParams:
        return _validate_range(params, default_to_month=False)

    def collect(self, params: ReportParams) -> Any:
        bookings = [
            b
            for b in self.source.bookings(NON_CANCELLED, params.date_from, params.date_to)
            if (params.date_from is None or b.check_in >= params.date_from)
            and (params.date_to is None or b.check_in <= params.date_to)
        ]
        return self.source.categories(), bookings

    def aggregate(self, data: Any, params: ReportParams) -> dict[str, Any]:
        categories, bookings = data
        rows = {name: {"category": name, "bookings": 0, "nights": 0, "revenue": 0.0} for name in categories}
        for b in bookings:
            row = rows.setdefault(b.category, {"category": b.category, "bookings": 0, "nights": 0, "revenue": 0.0})
            row["bookings"] += 1
            row["nights"] += b.nights
            row["revenue"] += b.total_price
        total = len(bookings)
        items = []
        for row in rows.values():
            row["revenue"] = money(row["revenue"])
            row["share_percent"] = percent(row["bookings"], total)
            items.append(row)
        items.sort(key=lambda r: (-r["bookings"], -r["revenue"]))
        return {"items": items}


class RegularCustomersReport(BaseReport):
    code = "regular-customers"
    title = "Постійні клієнти"

    def validate(self, params: ReportParams) -> ReportParams:
        min_bookings = params.min_bookings if params.min_bookings is not None else 2
        if min_bookings < 1:
            raise ValidationFailed("Мінімальна кількість бронювань має бути не менше 1")
        return ReportParams(params.today, None, None, None, min_bookings)

    def collect(self, params: ReportParams) -> Any:
        return self.source.customers(), self.source.bookings(REVENUE_BOOKING_STATUSES)

    def aggregate(self, data: Any, params: ReportParams) -> dict[str, Any]:
        customers, bookings = data
        by_user: dict[int, list[BookingRecord]] = defaultdict(list)
        for b in bookings:
            by_user[b.user_id].append(b)
        items = []
        for c in customers:
            own = by_user.get(c.user_id, [])
            if len(own) < (params.min_bookings or 1):
                continue
            stays = [b for b in own if b.status in (BookingStatus.COMPLETED.value, BookingStatus.CHECKED_IN.value)]
            completed = [b for b in own if b.status == BookingStatus.COMPLETED.value]
            items.append(
                {
                    "user_id": c.user_id,
                    "full_name": c.full_name,
                    "email": c.email,
                    "phone": c.phone,
                    "bookings": len(own),
                    "nights": sum(b.nights for b in completed),
                    "total_spent": money(sum(b.total_price for b in completed)),
                    "bonus_balance": c.bonus_balance,
                    "last_stay": max((b.check_in for b in stays), default=None),
                }
            )
        items.sort(key=lambda r: (-r["bookings"], -r["total_spent"]))
        return {"items": items}
