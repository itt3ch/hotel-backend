# Система управління готелем — Backend

REST API для веб-додатку управління готелем (курсова робота): каталог номерів з фільтрами,
онлайн-бронювання з додатковими послугами та розрахунком вартості, особистий кабінет з
бонусною програмою, адмін-панель і звіти (завантаженість, дохід по місяцях, популярність
категорій, постійні клієнти).

**Стек:** Python 3.12, FastAPI, SQLAlchemy 2.x (ORM), SQLite, Pydantic v2, PyJWT,
pytest.

## Швидкий старт

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt

# (необов'язково) створити/перестворити демо-дані
python -m app.seed            # заповнює порожню БД
python -m app.seed --reset    # видаляє все і заповнює заново

uvicorn app.main:app --reload --port 8000
```

- API: <http://localhost:8000/api>
- Swagger UI: <http://localhost:8000/docs> (кнопка **Authorize** — вставте `access_token`)
- ReDoc: <http://localhost:8000/redoc>
- Завантажені фото: `http://localhost:8000/static/uploads/...`

При першому запуску таблиці створюються автоматично, а якщо БД порожня — автоматично
додаються демо-дані (файл `hotel.db` у корені проєкту).

### Тести

```bash
pytest -q
```

Тести використовують окрему in-memory SQLite базу.

### Налаштування (змінні середовища, префікс `HOTEL_`)

| Змінна | За замовчуванням |
|---|---|
| `HOTEL_DATABASE_URL` | `sqlite:///<repo>/hotel.db` |
| `HOTEL_JWT_SECRET` | dev-секрет (змініть у продакшені) |
| `HOTEL_ACCESS_TOKEN_EXPIRE_MINUTES` | `10080` (7 днів) |
| `HOTEL_AUTO_SEED` | `true` |
| `HOTEL_CORS_ORIGINS` | `["http://localhost:5173","http://127.0.0.1:5173"]` |

## Демо-акаунти

| Роль | Email | Пароль |
|---|---|---|
| Адміністратор | `admin@hotel.ua` | `admin123` |
| Клієнт (історія бронювань, бонуси) | `client@hotel.ua` | `client123` |
| Інші клієнти | `maria.shevchenko@gmail.com`, `andriy.bondarenko@ukr.net`, `olena.tkachenko@gmail.com`, `dmytro.kravchenko@gmail.com`, `iryna.melnyk@ukr.net`, `taras.boyko@gmail.com` | `client123` |

Демо-дані: 3 категорії (Економ / Стандарт / Люкс), 8 зручностей, 12 номерів з фото,
10 послуг (харчування, трансфер, SPA, інше), ~45 бронювань за останні 12 місяців
(завершені, скасовані, майбутні, поточні заселення) та узгоджена історія бонусів.

## Архітектура

```
app/
├── api/            # REST-роутери (тонкі контролери) + обробка помилок
│   └── routers/    # auth, users, catalog, bookings, admin_catalog, admin_operations, admin_reports
├── core/           # конфігурація (Singleton), БД, безпека (JWT, PBKDF2), DI-контейнер, Clock
├── domain/         # чиста бізнес-логіка, не залежить від FastAPI/SQLAlchemy
│   ├── pricing/    # Strategy + Decorator + Builder (розрахунок вартості)
│   ├── booking/    # State (життєвий цикл), Chain of Responsibility (валідація)
│   ├── catalog/    # Composite/Specification (фільтри каталогу)
│   ├── reports/    # Factory Method + Template Method (звіти)
│   ├── events.py   # Observer (доменні події)
│   └── policy.py   # HotelPolicy — бізнес-налаштування
├── models/         # ORM-моделі SQLAlchemy 2.x
├── repositories/   # Repository (порти + SQLAlchemy-адаптери), Unit of Work
├── schemas/        # Pydantic DTO (контракт API)
├── services/       # прикладні сервіси / use cases, BookingFacade, Observers, BookingBuilder
├── seed.py         # демо-дані
└── main.py         # фабрика застосунку FastAPI
```

Потік залежностей: `api → services → domain`, `services → repositories (через абстракції)`,
`repositories → models/domain`. Домен нічого не знає про HTTP чи БД.

Детальний опис шаблонів проєктування (Strategy, Decorator, Builder, State, Observer,
Factory Method, Template Method, Chain of Responsibility, Composite, Singleton, Facade),
їх розташування та взаємодії — у [docs/PATTERNS.md](docs/PATTERNS.md).

## Проєктна документація (UML)

- [docs/USE_CASES.md](docs/USE_CASES.md) — аналіз предметної області, актори та
  діаграма варіантів використання (Mermaid + PlantUML
  [`docs/diagrams/use_cases.puml`](docs/diagrams/use_cases.puml)).
- [docs/CLASS_DIAGRAM.md](docs/CLASS_DIAGRAM.md) — UML-діаграми класів: шари/пакети,
  сутності БД, ціноутворення (Strategy + Decorator + Builder), бронювання (State, Chain of
  Responsibility, Observer, Facade), звіти (Template Method + Factory Method), каталог
  (Composite), репозиторії та Unit of Work, сервісний шар; діаграма станів бронювання та
  діаграма послідовності «Створення бронювання». PlantUML-джерела:
  [`docs/diagrams/class_diagram.puml`](docs/diagrams/class_diagram.puml),
  [`docs/diagrams/domain_entities.puml`](docs/diagrams/domain_entities.puml).
- [docs/PATTERNS.md](docs/PATTERNS.md) — опис шаблонів проєктування.
- PNG-версії всіх Mermaid-діаграм — у [docs/diagrams/](docs/diagrams/).

## Бізнес-правила (коротко)

- Ночей = `check_out − check_in` (≥ 1); дата заїзду не в минулому; гостей ≤ місткість.
- Номер зайнятий, якщо є бронювання зі статусом `pending/confirmed/checked_in`, що
  перетинається з періодом.
- Ніч у п'ятницю та суботу: `+weekend_markup_percent` (15%).
- Від `long_stay_min_nights` (7) ночей: знижка `long_stay_discount_percent` (10%) від
  вартості проживання.
- Послуги: `per_stay` = ціна × к-сть; `per_night` = ціна × к-сть × ночі;
  `per_person_night` = ціна × гості × ночі.
- Бонуси: 1 бал = 1 грн; оплата бонусами ≤ min(баланс, 30% суми); нарахування
  `floor(total × 5%)` при завершенні бронювання; повернення використаних бонусів при
  скасуванні.
- Статуси: `pending → confirmed | cancelled`, `confirmed → checked_in | cancelled`,
  `checked_in → completed`. Клієнт може скасувати `pending/confirmed` не пізніше ніж за
  `free_cancellation_hours` (24 год) до заїзду (заїзд о 14:00); продовжити —
  `pending/confirmed/checked_in`, якщо номер вільний.

## Основні ендпоінти

Публічні / клієнтські: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`,
`GET /api/categories`, `GET /api/amenities`, `GET /api/services`, `GET /api/rooms`,
`GET /api/rooms/{id}`, `GET /api/rooms/{id}/booked-dates`, `POST /api/bookings/quote`,
`POST /api/bookings`, `GET /api/bookings/my`, `GET /api/bookings/{id}`,
`POST /api/bookings/{id}/cancel`, `POST /api/bookings/{id}/extend/quote`,
`POST /api/bookings/{id}/extend`, `GET /api/users/me/bonuses`, `PUT /api/users/me`.

Адміністративні (`/api/admin/...`): dashboard, CRUD номерів/фото/категорій/зручностей/послуг,
бронювання та дії над ними, клієнти та коригування бонусів, налаштування, журнал аудиту,
звіти `reports/occupancy`, `reports/revenue`, `reports/category-popularity`,
`reports/regular-customers`. Повний перелік — у Swagger (`/docs`).
