from datetime import date

import pytest

from app.domain.policy import HotelPolicy
from app.domain.pricing import PriceQuoteBuilder, ServiceItem
from app.domain.pricing.night_strategies import BaseNightPricing, WeekendMarkupPricing, night_strategy_for
from app.domain.pricing.service_strategies import ServicePricingRegistry

MONDAY = date(2026, 11, 30)  # a Monday
FRIDAY = date(2026, 12, 4)
POLICY = HotelPolicy()  # contract defaults: 5% earn, 30% max bonus, 7 nights -> -10%, +15% weekend


def build(check_in, check_out, guests=2, price=1000, services=(), bonus=(0, 0), policy=POLICY):
    return (
        PriceQuoteBuilder(policy)
        .for_stay(check_in, check_out, guests)
        .with_room_price(price)
        .with_services(list(services))
        .pay_with_bonus(*bonus)
        .build()
    )


def test_weekday_nights_cost_base_price():
    quote = build(MONDAY, date(2026, 12, 3))  # Mon, Tue, Wed nights
    assert quote.nights == 3
    assert quote.room_cost == 3000
    assert quote.total == 3000


def test_weekend_markup_applies_to_friday_and_saturday_nights():
    quote = build(FRIDAY, date(2026, 12, 7))  # Fri, Sat, Sun nights
    assert quote.room_cost == 1150 + 1150 + 1000
    assert any("вихідні" in line.label for line in quote.lines)


def test_strategy_selection_depends_on_policy():
    assert isinstance(night_strategy_for(HotelPolicy(weekend_markup_percent=0)), BaseNightPricing)
    assert isinstance(night_strategy_for(POLICY), WeekendMarkupPricing)


def test_long_stay_discount_from_min_nights():
    short = build(MONDAY, date(2026, 12, 6))  # 6 nights
    assert short.discount == 0
    long = build(MONDAY, date(2026, 12, 7))  # 7 nights incl. Fri+Sat
    assert long.room_cost == 7300
    assert long.discount == pytest.approx(730)
    assert long.total == pytest.approx(6570)


@pytest.mark.parametrize(
    ("pricing_type", "quantity", "expected"),
    [("per_stay", 2, 1000), ("per_night", 2, 3000), ("per_person_night", 5, 4 * 3 * 500)],
)
def test_service_pricing_strategies(pricing_type, quantity, expected):
    item = ServiceItem(1, "Послуга", 500, pricing_type, quantity)
    quote = build(MONDAY, date(2026, 12, 3), guests=4, services=[item])
    assert quote.services_cost == expected
    assert quote.total == 3000 + expected


def test_unknown_pricing_type_is_rejected():
    with pytest.raises(Exception):
        ServicePricingRegistry().for_type("per_minute")


def test_bonus_capped_by_max_payment_percent():
    quote = build(MONDAY, date(2026, 12, 3), bonus=(5000, 5000))
    assert quote.bonus_used == 900  # 30% of 3000
    assert quote.total == 2100


def test_bonus_capped_by_balance_and_request():
    assert build(MONDAY, date(2026, 12, 3), bonus=(500, 200)).bonus_used == 200
    assert build(MONDAY, date(2026, 12, 3), bonus=(100, 2000)).bonus_used == 100


def test_bonus_to_earn_is_floor_of_percent_of_total():
    quote = build(MONDAY, date(2026, 12, 3), price=999.99)
    assert quote.bonus_to_earn == int(quote.total * 5 // 100)


def test_decorators_compose_in_order_and_produce_lines():
    breakfast = ServiceItem(1, "Сніданок", 250, "per_person_night")
    quote = build(MONDAY, date(2026, 12, 8), services=[breakfast], bonus=(300, 300))
    labels = [line.label for line in quote.lines]
    assert labels[0].startswith("Проживання")
    assert labels[-1] == "Оплата бонусами"
    assert quote.total == pytest.approx(quote.room_cost + quote.services_cost - quote.discount - 300)
