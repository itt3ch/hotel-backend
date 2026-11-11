"""Value objects of the pricing subsystem."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.domain.utils import money


@dataclass(frozen=True, slots=True)
class PriceLine:
    label: str
    amount: float  # negative = discount


@dataclass(frozen=True, slots=True)
class ServiceItem:
    """A service chosen for the stay (snapshot of the catalog entry + quantity)."""

    service_id: int
    name: str
    unit_price: float
    pricing_type: str
    quantity: int = 1


@dataclass(frozen=True, slots=True)
class ServiceCharge:
    item: ServiceItem
    total: float


@dataclass(frozen=True, slots=True)
class StayContext:
    """Input of the pricing pipeline."""

    check_in: date
    check_out: date
    guests: int
    price_per_night: float

    @property
    def nights(self) -> int:
        return (self.check_out - self.check_in).days


@dataclass(slots=True)
class PriceQuote:
    """Mutable accumulator that the price components/decorators fill in."""

    nights: int
    room_cost: float = 0.0
    services_cost: float = 0.0
    discount: float = 0.0
    bonus_used: int = 0
    bonus_to_earn: int = 0
    lines: list[PriceLine] = field(default_factory=list)
    service_charges: list[ServiceCharge] = field(default_factory=list)

    @property
    def subtotal(self) -> float:
        """Total before bonus payment."""
        return money(self.room_cost + self.services_cost - self.discount)

    @property
    def total(self) -> float:
        return money(max(self.subtotal - self.bonus_used, 0))

    def add_line(self, label: str, amount: float) -> None:
        self.lines.append(PriceLine(label, money(amount)))

    def as_dict(self) -> dict:
        return {
            "nights": self.nights,
            "room_cost": money(self.room_cost),
            "services_cost": money(self.services_cost),
            "discount": money(self.discount),
            "bonus_used": self.bonus_used,
            "total": self.total,
            "bonus_to_earn": self.bonus_to_earn,
            "lines": [{"label": line.label, "amount": line.amount} for line in self.lines],
        }
