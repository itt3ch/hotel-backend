"""Demo data: categories, amenities, rooms, services, users and a year of bookings.

Usage::

    python -m app.seed           # seed an empty database
    python -m app.seed --reset   # drop everything and seed again

Bookings are priced by the real pricing pipeline (``BookingBuilder`` →
``PriceQuoteBuilder`` → decorators/strategies), and bonus transactions are
replayed in chronological order so balances match the ledger exactly.
"""
from __future__ import annotations

import argparse
import random
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from app.core.config import get_settings
from app.core.database import Database
from app.core.security import PasswordHasher
from app.domain.enums import BonusTransactionType, BookingStatus, UserRole
from app.domain.policy import HotelPolicy
from app.models import (
    Amenity,
    AuditLog,
    BonusTransaction,
    Booking,
    HotelSettings,
    Room,
    RoomCategory,
    RoomPhoto,
    Service,
    User,
)
from app.services.booking_builder import BookingBuilder

U = "https://images.unsplash.com/photo-{}?w=1200&q=80&auto=format&fit=crop"

CATEGORIES = [
    ("economy", "Економ", "Компактні затишні номери з усім необхідним для короткого перебування за доступною ціною."),
    ("standard", "Стандарт", "Просторі номери з сучасним ремонтом, зручним робочим місцем та видом на місто."),
    ("luxury", "Люкс", "Розкішні номери підвищеної комфортності з окремою вітальнею, преміальною косметикою та сервісом."),
]

AMENITIES = [
    ("Wi-Fi", "wifi"),
    ("Телевізор", "tv"),
    ("Кондиціонер", "ac"),
    ("Міні-бар", "minibar"),
    ("Балкон", "balcony"),
    ("Джакузі", "jacuzzi"),
    ("Сейф", "safe"),
    ("Кухня", "kitchen"),
]

# number, category, title, price, capacity, floor, area, amenities, photos, description
ROOMS = [
    ("101", "economy", "Одномісний економ", 900, 1, 1, 14, ["wifi", "tv"],
     ["1505693416388-ac5ce068fe85", "1552321554-5fefe8c9ef14"],
     "Затишний одномісний номер для ділових поїздок: зручне ліжко, робочий стіл, душова кабіна. "
     "Ідеальний вибір для короткого перебування у місті."),
    ("102", "economy", "Двомісний економ", 1100, 2, 1, 16, ["wifi", "tv", "ac"],
     ["1522771739844-6a9f6d5f14af", "1584132967334-10e028bd69f7"],
     "Світлий номер з двоспальним ліжком та кондиціонером. Тиха сторона будинку, вікна у внутрішній двір."),
    ("103", "economy", "Економ з двома ліжками", 1200, 2, 1, 18, ["wifi", "tv", "ac"],
     ["1540518614846-7eded433c457", "1595576508898-0ad5c879a061"],
     "Номер з двома окремими ліжками — зручно для друзів або колег. Є шафа, міні-холодильник та чайник."),
    ("104", "economy", "Тримісний економ", 1400, 3, 1, 22, ["wifi", "tv", "ac", "safe"],
     ["1598928506311-c55ded91a20c", "1586023492125-27b2c045efd7"],
     "Бюджетний варіант для невеликої компанії: двоспальне та додаткове односпальне ліжко, сейф."),
    ("201", "standard", "Стандарт з видом на місто", 1800, 2, 2, 24, ["wifi", "tv", "ac", "minibar", "safe"],
     ["1631049307264-da0ec9d70304", "1611892440504-42a792e24d32", "1584132967334-10e028bd69f7"],
     "Сучасний номер з панорамним вікном на центр міста, ліжком king-size, міні-баром та кавоваркою."),
    ("202", "standard", "Стандарт з балконом", 2000, 2, 2, 26, ["wifi", "tv", "ac", "minibar", "balcony"],
     ["1590490360182-c33d57733427", "1566665797739-1674de7a421a", "1552321554-5fefe8c9ef14"],
     "Номер з власним балконом, де приємно випити ранкову каву. Двоспальне ліжко, робоча зона."),
    ("203", "standard", "Стандарт тримісний", 2300, 3, 2, 30, ["wifi", "tv", "ac", "minibar", "safe"],
     ["1618773928121-c32242e63f39", "1596394516093-501ba68a0ba6"],
     "Просторий номер для трьох гостей: двоспальне ліжко та розкладний диван, велика ванна кімната."),
    ("204", "standard", "Сімейний стандарт", 2700, 4, 2, 35, ["wifi", "tv", "ac", "minibar", "balcony", "safe"],
     ["1591088398332-8a7791972843", "1609766857041-ed402ea8069a", "1564501049412-61c2a3083791"],
     "Сімейний номер з двома кімнатами, дитячими принадлежностями за запитом та балконом."),
    ("301", "luxury", "Люкс з джакузі", 4200, 2, 3, 45, ["wifi", "tv", "ac", "minibar", "jacuzzi", "safe"],
     ["1582719478250-c89cae4dc85b", "1629140727571-9b5c6f6267b4", "1600210492486-724fe5c67fb0"],
     "Романтичний люкс з джакузі, ліжком king-size, халатами та преміальною косметикою. "
     "Ідеально для особливих подій."),
    ("302", "luxury", "Панорамний люкс", 4800, 2, 3, 52, ["wifi", "tv", "ac", "minibar", "balcony", "jacuzzi", "safe"],
     ["1578683010236-d716f9a3f461", "1616594039964-ae9021a400a0", "1600585154340-be6161a56a0c"],
     "Люкс на верхньому поверсі з панорамними вікнами, терасою та окремою вітальнею."),
    ("303", "luxury", "Президентський люкс", 6500, 4, 3, 75,
     ["wifi", "tv", "ac", "minibar", "balcony", "jacuzzi", "safe", "kitchen"],
     ["1560448204-e02f11c3d0e2", "1554995207-c18c203602cb", "1520250497591-112f2f40a3f4"],
     "Найрозкішніший номер готелю: дві спальні, вітальня, кухня, джакузі та персональний консьєрж."),
    ("304", "luxury", "Люкс апартаменти", 5500, 3, 3, 60, ["wifi", "tv", "ac", "minibar", "safe", "kitchen"],
     ["1600210492486-724fe5c67fb0", "1571896349842-33c89424de2d"],
     "Апартаменти з повноцінною кухнею та обідньою зоною — для тривалого комфортного проживання."),
]

SERVICES = [
    ("Сніданок «шведський стіл»", "Різноманітний сніданок у ресторані готелю з 7:00 до 10:30.", "meal", 350, "per_person_night"),
    ("Повний пансіон", "Сніданок, обід та вечеря в ресторані готелю.", "meal", 950, "per_person_night"),
    ("Романтична вечеря", "Вечеря на двох при свічках з пляшкою вина.", "meal", 2200, "per_stay"),
    ("Трансфер з аеропорту", "Зустріч в аеропорту «Бориспіль» та доставка до готелю.", "transfer", 1200, "per_stay"),
    ("Трансфер на вокзал", "Комфортна поїздка до залізничного вокзалу.", "transfer", 500, "per_stay"),
    ("SPA-програма «Релакс»", "Сауна, хамам та басейн у SPA-центрі, 2 години.", "spa", 1500, "per_stay"),
    ("Масаж", "Класичний розслаблюючий масаж, 60 хвилин.", "spa", 1100, "per_stay"),
    ("Безлімітний доступ до SPA", "Необмежене відвідування басейну, сауни та тренажерного залу.", "spa", 400, "per_night"),
    ("Паркування", "Охоронюваний підземний паркінг.", "other", 200, "per_night"),
    ("Пізній виїзд", "Виїзд до 18:00 замість 12:00.", "other", 600, "per_stay"),
]

CLIENTS = [
    ("client@hotel.ua", "client123", "Олександр Коваленко", "+380671234567"),
    ("maria.shevchenko@gmail.com", "client123", "Марія Шевченко", "+380502345678"),
    ("andriy.bondarenko@ukr.net", "client123", "Андрій Бондаренко", "+380633456789"),
    ("olena.tkachenko@gmail.com", "client123", "Олена Ткаченко", "+380964567890"),
    ("dmytro.kravchenko@gmail.com", "client123", "Дмитро Кравченко", "+380975678901"),
    ("iryna.melnyk@ukr.net", "client123", "Ірина Мельник", "+380686789012"),
    ("taras.boyko@gmail.com", "client123", "Тарас Бойко", "+380937890123"),
]

#: how many past bookings each client gets (index in CLIENTS)
PAST_BOOKINGS = [6, 6, 5, 4, 4, 2, 1]


@dataclass
class PlannedBooking:
    user: User
    room: Room
    check_in: date
    nights: int
    guests: int
    status: str
    services: list[tuple[Service, int]] = field(default_factory=list)
    want_bonus: bool = False
    created_at: datetime = field(default_factory=datetime.now)

    @property
    def check_out(self) -> date:
        return self.check_in + timedelta(days=self.nights)


def is_empty(db: Database) -> bool:
    with db.session_factory() as session:
        return session.query(User).first() is None


def seed(db: Database, hasher: PasswordHasher | None = None, today: date | None = None) -> None:
    hasher = hasher or PasswordHasher(get_settings().password_hash_iterations)
    today = today or date.today()
    rng = random.Random(2026)
    policy = HotelPolicy()

    with db.session_factory() as session:
        session.add(HotelSettings(id=1, **{k: getattr(policy, k) for k in HotelPolicy.__dataclass_fields__}))

        categories = {code: RoomCategory(code=code, name=name, description=desc) for code, name, desc in CATEGORIES}
        session.add_all(categories.values())
        amenities = {icon: Amenity(name=name, icon=icon) for name, icon in AMENITIES}
        session.add_all(amenities.values())

        rooms: list[Room] = []
        for number, cat, title, price, cap, floor, area, am, photos, desc in ROOMS:
            room = Room(
                number=number, title=title, description=desc, category=categories[cat], price_per_night=price,
                capacity=cap, floor=floor, area=area, is_active=True, amenities=[amenities[a] for a in am],
                photos=[RoomPhoto(url=U.format(p), position=i) for i, p in enumerate(photos)],
            )
            rooms.append(room)
        session.add_all(rooms)

        services = [
            Service(name=n, description=d, category=c, price=p, pricing_type=t, is_active=True)
            for n, d, c, p, t in SERVICES
        ]
        session.add_all(services)

        admin = User(
            email="admin@hotel.ua", password_hash=hasher.hash("admin123"), full_name="Адміністратор Готелю",
            phone="+380441234567", role=UserRole.ADMIN.value, bonus_balance=0,
            created_at=datetime.combine(today - timedelta(days=400), time(9, 0)),
        )
        session.add(admin)
        clients = []
        for i, (email, pwd, name, phone) in enumerate(CLIENTS):
            clients.append(
                User(
                    email=email, password_hash=hasher.hash(pwd), full_name=name, phone=phone,
                    role=UserRole.CLIENT.value, bonus_balance=0,
                    created_at=datetime.combine(today - timedelta(days=380 - i * 9), time(10 + i, 15)),
                )
            )
        session.add_all(clients)
        session.flush()

        plans = _plan_bookings(rng, today, clients, rooms, services)
        _materialise(session, plans, policy, today, rng)
        session.commit()


def _overlaps(taken: dict[int, list[tuple[date, date]]], room: Room, ci: date, co: date) -> bool:
    return any(ci < b_co and b_ci < co for b_ci, b_co in taken.get(room.id, []))


def _pick_services(rng: random.Random, services: list[Service]) -> list[tuple[Service, int]]:
    k = rng.choices([0, 1, 2, 3], weights=[3, 4, 3, 1])[0]
    return [(s, 1 if s.pricing_type != "per_stay" or rng.random() < 0.8 else 2) for s in rng.sample(services, k)]


def _plan_bookings(rng, today, clients, rooms, services) -> list[PlannedBooking]:
    taken: dict[int, list[tuple[date, date]]] = {}
    plans: list[PlannedBooking] = []
    by_number = {r.number: r for r in rooms}

    def add(plan: PlannedBooking) -> bool:
        if _overlaps(taken, plan.room, plan.check_in, plan.check_out):
            return False
        if plan.status != BookingStatus.CANCELLED.value:
            taken.setdefault(plan.room.id, []).append((plan.check_in, plan.check_out))
        lead = rng.randint(3, 30)
        plan.created_at = datetime.combine(plan.check_in - timedelta(days=lead), time(rng.randint(8, 22), rng.randint(0, 59)))
        latest = min(datetime.combine(today, time(0, 0)), datetime.now()) - timedelta(hours=1)
        if plan.created_at > latest:
            plan.created_at = latest - timedelta(days=rng.randint(0, 3), hours=rng.randint(0, 12))
        plans.append(plan)
        return True

    main = clients[0]
    # Fixed scenarios so the UI always has something interesting to show.
    add(PlannedBooking(main, by_number["202"], today - timedelta(days=2), 5, 2, BookingStatus.CHECKED_IN.value,
                       [(services[0], 1)], want_bonus=False))
    add(PlannedBooking(main, by_number["301"], today + timedelta(days=21), 4, 2, BookingStatus.CONFIRMED.value,
                       [(services[3], 1), (services[5], 1)], want_bonus=False))
    add(PlannedBooking(clients[1], by_number["303"], today + timedelta(days=10), 7, 4, BookingStatus.PENDING.value,
                       [(services[1], 1)]))
    add(PlannedBooking(clients[2], by_number["201"], today + timedelta(days=4), 3, 2, BookingStatus.CONFIRMED.value,
                       [(services[0], 1)]))
    add(PlannedBooking(clients[3], by_number["104"], today + timedelta(days=6), 2, 3, BookingStatus.PENDING.value))
    add(PlannedBooking(clients[4], by_number["302"], today + timedelta(days=35), 3, 2, BookingStatus.PENDING.value,
                       [(services[2], 1)]))
    add(PlannedBooking(clients[5], by_number["203"], today + timedelta(days=14), 2, 2, BookingStatus.CANCELLED.value))
    add(PlannedBooking(clients[1], by_number["102"], today - timedelta(days=1), 3, 2, BookingStatus.CHECKED_IN.value))

    # Recent activity (for the occupancy report & dashboard).
    for client in clients[:6] + clients[:4]:
        for _ in range(20):
            room = rng.choice(rooms)
            ci = today - timedelta(days=rng.randint(5, 28))
            nights = rng.randint(2, 4)
            if ci + timedelta(days=nights) >= today:
                continue
            if add(PlannedBooking(client, room, ci, nights, rng.randint(1, room.capacity), BookingStatus.COMPLETED.value,
                                  _pick_services(rng, services), want_bonus=rng.random() < 0.3)):
                break

    # Historical bookings over the past 12 months.
    for client, count in zip(clients, PAST_BOOKINGS):
        made = 0
        attempts = 0
        while made < count and attempts < 200:
            attempts += 1
            room = rng.choices(rooms, weights=[3, 3, 3, 2, 4, 4, 3, 2, 2, 2, 1, 1])[0]
            ci = today - timedelta(days=rng.randint(30, 360))
            nights = rng.choices([1, 2, 3, 4, 5, 7, 8, 10], weights=[2, 5, 5, 3, 2, 2, 1, 1])[0]
            if ci + timedelta(days=nights) >= today:
                continue
            status = BookingStatus.CANCELLED.value if rng.random() < 0.15 else BookingStatus.COMPLETED.value
            plan = PlannedBooking(client, room, ci, nights, rng.randint(1, room.capacity), status,
                                  _pick_services(rng, services), want_bonus=rng.random() < 0.35)
            if add(plan):
                made += 1
    return plans


def _materialise(session, plans: list[PlannedBooking], policy: HotelPolicy, today: date, rng: random.Random) -> None:
    """Replay booking creation/completion events in time order to keep bonuses consistent."""
    events: list[tuple[datetime, int, PlannedBooking]] = []
    for plan in plans:
        events.append((plan.created_at, 0, plan))
        if plan.status == BookingStatus.COMPLETED.value:
            events.append((datetime.combine(plan.check_out, time(12, 0)), 1, plan))
        elif plan.status == BookingStatus.CANCELLED.value:
            cancel_at = min(plan.created_at + timedelta(days=rng.randint(1, 3)),
                            datetime.combine(plan.check_in, time(9, 0)) - timedelta(days=1))
            cancel_at = min(max(cancel_at, plan.created_at + timedelta(hours=1)), datetime.now())
            events.append((cancel_at, 2, plan))
    events.sort(key=lambda e: (e[0], e[1]))

    booking_of: dict[int, Booking] = {}
    for moment, kind, plan in events:
        user = plan.user
        if kind == 0:
            builder = BookingBuilder(policy).for_user(user).for_room(plan.room).stay(
                plan.check_in, plan.check_out, plan.guests)
            for service, qty in plan.services:
                builder.add_service(service, qty)
            if plan.want_bonus and user.bonus_balance >= 200:
                builder.pay_with_bonus(rng.randint(100, user.bonus_balance // 2), user.bonus_balance)
            booking = builder.build()
            booking.status = plan.status
            booking.created_at = moment
            booking.updated_at = moment
            session.add(booking)
            session.flush()
            booking_of[id(plan)] = booking
            session.add(AuditLog(event="BookingCreated", booking_id=booking.id, actor_id=user.id, created_at=moment,
                                 message=f"Створено бронювання №{booking.id} (номер {plan.room.number})"))
            if booking.bonus_used:
                _tx(session, user, -booking.bonus_used, BonusTransactionType.SPEND,
                    f"Оплата бронювання №{booking.id}", booking.id, moment)
        elif kind == 1:
            booking = booking_of[id(plan)]
            _tx(session, user, booking.bonus_earned, BonusTransactionType.EARN,
                f"Нарахування за бронювання №{booking.id}", booking.id, moment)
            booking.updated_at = moment
        else:
            booking = booking_of[id(plan)]
            if booking.bonus_used:
                _tx(session, user, booking.bonus_used, BonusTransactionType.REFUND,
                    f"Повернення бонусів: скасування №{booking.id}", booking.id, moment)
            booking.updated_at = moment
    session.flush()


def _tx(session, user: User, amount: int, tx_type: BonusTransactionType, description: str,
        booking_id: int, moment: datetime) -> None:
    if amount == 0:
        return
    user.change_bonus_balance(amount)
    session.add(BonusTransaction(user_id=user.id, booking_id=booking_id, amount=amount, type=tx_type.value,
                                 description=description, created_at=moment))


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the hotel database with demo data")
    parser.add_argument("--reset", action="store_true", help="drop all tables before seeding")
    args = parser.parse_args()
    # Windows-консоль може мати кодування cp125x — інакше українські повідомлення падають з UnicodeEncodeError.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    settings = get_settings()
    db = Database(settings.database_url)
    if args.reset:
        db.drop_all()
    db.create_all()
    if not is_empty(db):
        print("База даних вже містить дані. Використайте --reset, щоб перестворити її.")
        return
    seed(db)
    print("Демо-дані успішно створено.")
    print("  admin:  admin@hotel.ua / admin123")
    print("  client: client@hotel.ua / client123")


if __name__ == "__main__":
    main()
