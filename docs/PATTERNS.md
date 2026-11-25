# Шаблони проєктування у бекенді «Система управління готелем»

Документ описує, які GoF-шаблони застосовано, де саме вони знаходяться (файл → клас),
навіщо їх обрано та як вони взаємодіють між собою. Кожен клас-учасник у коді позначено
docstring-ом `Pattern: <назва> — <причина>`.

## Загальна схема взаємодії

```
HTTP-запит ──► Router (app/api, тонкий)
                 │  Depends(...)  ── DI-контейнер app/core/deps.py (Singleton Settings)
                 ▼
          BookingFacade  (Facade, GRASP Controller)
                 │
   ┌─────────────┼──────────────────────────────────────────────────────┐
   │ 1. BookingValidator-ланцюжок (Chain of Responsibility)              │
   │      DatesValidator → RoomActiveValidator → CapacityValidator       │
   │      → AvailabilityValidator → BonusValidator                       │
   │ 2. BookingBuilder (Builder, GRASP Creator)                          │
   │      └─ PriceQuoteBuilder (Builder) збирає конвеєр Decorator-ів:    │
   │           RoomCostComponent(NightPricingStrategy)  ← Strategy       │
   │           └ ServicesDecorator(ServicePricingRegistry) ← Strategy    │
   │             └ LongStayDiscountDecorator                             │
   │               └ BonusPaymentDecorator                               │
   │ 3. BookingStateMachine + BookingState-и (State)                     │
   │ 4. EventPublisher → Observer-и (Observer)                           │
   │      BonusSpendObserver, BonusAccrualObserver,                      │
   │      BonusRefundObserver, AuditLogObserver                          │
   │ 5. Repositories + Unit of Work (збереження, одна транзакція)        │
   └─────────────────────────────────────────────────────────────────────┘

Звіти:  Router → ReportService → ReportFactory (Factory Method)
          → BaseReport.generate() (Template Method) → ReportDataSource (репозиторій)
Каталог: Router → CatalogService → RoomFilterBuilder → AndSpecification (Composite)
```

Типовий сценарій «створити бронювання»:
1. `POST /api/bookings` → роутер викликає лише `BookingFacade.create()`.
2. Фасад формує `BookingValidationContext` і проганяє **ланцюжок валідаторів**. Перший
   валідатор, що знайшов порушення, кидає доменний виняток (400/409); `BonusValidator`
   нормалізує кількість бонусів (не більше балансу).
3. Фасад налаштовує **BookingBuilder** (номер, дати, гості, послуги, бонуси).
   `build()` делегує обчислення **PriceQuoteBuilder**, який будує ланцюжок **декораторів**
   над базовим компонентом. Базовий компонент для кожної ночі використовує **стратегію**
   ціни ночі (з надбавкою за вихідні чи без), а `ServicesDecorator` — **стратегію** для
   кожного `pricing_type` послуги.
4. Builder створює агрегат `Booking` + `BookingService` у статусі `pending` (**State**).
5. Фасад публікує `BookingCreated` → **спостерігачі** списують бонуси та пишуть аудит.
6. `UnitOfWork.commit()` фіксує все однією транзакцією.

Зміна статусу (`/cancel`, `/admin/bookings/{id}/action`) проходить через
`BookingStateMachine.apply()` (**State**), після чого публікується `BookingStatusChanged`,
на яку реагують `BonusAccrualObserver` (нарахування при `completed`),
`BonusRefundObserver` (повернення бонусів при `cancelled`) та `AuditLogObserver`.
Поле `allowed_actions` у `BookingOut` обчислюється тими ж об'єктами-станами.

---

## 1. Strategy (Стратегія)

| Де | Класи |
|---|---|
| `app/domain/pricing/night_strategies.py` | `NightPricingStrategy` (абстрактна), `BaseNightPricing`, `WeekendMarkupPricing`, фабрична функція `night_strategy_for(policy)` |
| `app/domain/pricing/service_strategies.py` | `ServicePricingStrategy` (абстрактна), `PerStayPricing`, `PerNightPricing`, `PerPersonNightPricing`, реєстр `ServicePricingRegistry` |

**Навіщо.** Алгоритми ціноутворення змінюються незалежно від решти системи: тариф ночі
(базовий / з надбавкою у пт-сб) та спосіб тарифікації послуги (`per_stay`, `per_night`,
`per_person_night`). Замість `if/elif` використовується поліморфізм; новий тариф
(сезонний, святковий) додається новим класом — принцип відкритості/закритості (OCP).

**Взаємодія.** `RoomCostComponent` (Decorator) отримує стратегію ночі через конструктор
(DIP), `ServicesDecorator` бере стратегію з `ServicePricingRegistry` за `pricing_type`.

## 2. Decorator (Декоратор)

| Де | Класи |
|---|---|
| `app/domain/pricing/components.py` | `PriceComponent` (Component), `RoomCostComponent` (ConcreteComponent), `PriceDecorator` (базовий декоратор), `ServicesDecorator`, `LongStayDiscountDecorator`, `BonusPaymentDecorator` |

**Навіщо.** Підсумкова ціна — це базова вартість проживання, до якої послідовно
«нашаровуються» послуги, знижка за тривале проживання та оплата бонусами. Кожен
декоратор додає свій рядок `PriceLine` у розрахунок і змінює відповідне поле
(`services_cost`, `discount`, `bonus_used`). Комбінації (без послуг, без бонусів для
анонімного користувача) збираються динамічно без вибуху підкласів.

**Взаємодія.** Ланцюжок декораторів будує `PriceQuoteBuilder` (Builder).

## 3. Builder (Будівельник)

| Де | Класи |
|---|---|
| `app/domain/pricing/builder.py` | `PriceQuoteBuilder` — покроково збирає параметри та конвеєр декораторів, `build()` → `PriceQuote` |
| `app/services/booking_builder.py` | `BookingBuilder` — fluent-інтерфейс `for_user().for_room().stay().add_service().pay_with_bonus()`; `quote()` → `PriceQuote`, `build()` → `Booking` з `BookingService` |

**Навіщо.** Бронювання має багато необов'язкових частин; будівельник прибирає
«телескопічні» конструктори й гарантує узгодженість (ціна завжди рахується тим самим
конвеєром). `BookingBuilder` — також GRASP **Creator**: він має всі дані для створення
`Booking`. Той самий будівельник використовується для попереднього розрахунку
(`/quote`), створення, продовження бронювання та генерації демо-даних (`app/seed.py`).

## 4. State (Стан)

| Де | Класи |
|---|---|
| `app/domain/booking/states.py` | `BookingState` (абстрактний), `PendingState`, `ConfirmedState`, `CheckedInState`, `CompletedState`, `CancelledState`; контекст `BookingStateMachine`; `BookingAction` |

**Навіщо.** Життєвий цикл бронювання
`pending → confirmed | cancelled`, `confirmed → checked_in | cancelled`,
`checked_in → completed` (термінальні: `completed`, `cancelled`) описано один раз —
кожен стан знає свої дозволені переходи, чи можна продовжити бронювання та чи може клієнт
його скасувати. Недозволений перехід → `TransitionNotAllowed` (HTTP 409).
`allowed_actions` у `BookingOut` для клієнта та адміністратора формується з тих самих
об'єктів (з урахуванням вікна безкоштовного скасування `free_cancellation_hours`).

## 5. Observer (Спостерігач)

| Де | Класи |
|---|---|
| `app/domain/events.py` | події `DomainEvent`, `BookingCreated`, `BookingStatusChanged`, `BookingExtended`; `EventObserver` (абстрактний), `EventPublisher` (Subject) |
| `app/services/observers.py` | `BonusSpendObserver`, `BonusAccrualObserver`, `BonusRefundObserver`, `AuditLogObserver`, `build_event_publisher(uow)` |

**Навіщо.** Побічні ефекти зміни статусу (бонуси, журнал аудиту) не повинні бути
«зашиті» у фасад. Фасад лише публікує подію; спостерігачі підписуються на потрібні типи
подій. Новий ефект (e-mail, SMS) = новий спостерігач, фасад не змінюється (Low Coupling,
OCP). Спостерігачі працюють у тій самій Unit of Work, тож бонуси та статус фіксуються
атомарно. `AuditLogObserver` записує події у таблицю `audit_log`
(`GET /api/admin/audit-log`).

## 6. Factory Method (Фабричний метод)

| Де | Класи |
|---|---|
| `app/domain/reports/factory.py` | `ReportFactory.create(report_type, source)` + реєстр класів звітів |

**Навіщо.** `ReportService` працює лише з абстракцією `BaseReport`; яку конкретну
реалізацію створити (`occupancy`, `revenue`, `category-popularity`, `regular-customers`),
вирішує фабрика. Новий звіт реєструється одним рядком.

## 7. Template Method (Шаблонний метод)

| Де | Класи |
|---|---|
| `app/domain/reports/base.py` | `BaseReport.generate()` — шаблонний метод: `validate → collect → aggregate → format` |
| `app/domain/reports/reports.py` | `OccupancyReport`, `RevenueReport`, `CategoryPopularityReport`, `RegularCustomersReport` |

**Навіщо.** Усі звіти мають однаковий алгоритм, а відрізняються кроками: параметри за
замовчуванням (поточний місяць / рік / мінімум 2 бронювання), набір даних і спосіб
агрегації. `validate`/`format` — хуки з типовою реалізацією, `collect`/`aggregate` —
абстрактні кроки. Дані звіти отримують через порт `ReportDataSource`
(`app/domain/reports/data.py`), реалізований `SqlAlchemyReportDataSource`
(`app/repositories/report_repository.py`), тому доменний код не залежить від ORM.

## 8. Chain of Responsibility (Ланцюжок обов'язків)

| Де | Класи |
|---|---|
| `app/domain/booking/validation.py` | `BookingValidator` (Handler), `DatesValidator`, `ExtensionDatesValidator`, `RoomActiveValidator`, `CapacityValidator`, `AvailabilityValidator`, `BonusValidator`; збирачі `create_booking_chain()`, `extend_booking_chain()` |

**Навіщо.** Кожне бізнес-правило бронювання — окремий обробник; ланцюжок зупиняється на
першому порушенні. Для продовження бронювання використовується інший ланцюжок (перевірка
лише нових ночей, без перевірки дати заїзду), а фасад отримує фабрики ланцюжків через
конструктор — їх можна підмінити в тестах. `AvailabilityValidator` залежить від протоколу
`AvailabilityChecker`, який реалізує `BookingRepository` (DIP).

## 9. Composite (+ Specification)

| Де | Класи |
|---|---|
| `app/domain/catalog/specifications.py` | `RoomSpecification` (Component, оператори `&`, `|`, `~`), листки `ActiveRoom`, `PriceRange`, `MinCapacity`, `InCategory`, `HasAllAmenities`, `AvailableRoom`; композити `AndSpecification`, `OrSpecification`, `NotSpecification` |
| `app/domain/catalog/filter_builder.py` | `RoomFilterBuilder` — перетворює query-параметри на дерево специфікацій |

**Навіщо.** Фільтри каталогу (ціна, місткість, категорія, зручності, вільні дати)
комбінуються довільно. Композит дозволяє працювати з деревом критеріїв так само, як з
одним критерієм (`spec.filter(rooms)`); новий фільтр = новий листок.

## 10. Singleton та Facade

**Singleton** — `app/core/config.py`: `Settings` + `get_settings()` з `lru_cache(maxsize=1)`.
Конфігурація інфраструктури (URL БД, секрет JWT, CORS, каталог завантажень) існує в
одному екземплярі на процес і є єдиною точкою доступу для DI-контейнера.
(Бізнес-налаштування, які змінює адміністратор, зберігаються в БД — `HotelSettings`
→ value object `HotelPolicy`.)

**Facade** — `app/services/booking_facade.py`: `BookingFacade`. Надає роутерам простий
інтерфейс (`quote`, `create`, `cancel`, `extend_quote`, `extend`, `admin_action`, `present`)
і приховує взаємодію Builder → Chain → Decorator + Strategy → State → Observer →
Repository/UoW. Одночасно це GRASP **Controller** для системних подій бронювання.

---

## Архітектурні шаблони та принципи

- **Шарова (clean) архітектура**: `api` (тонкі роутери) → `services` (use cases) →
  `domain` (чиста бізнес-логіка без FastAPI/SQLAlchemy) ← `repositories` (адаптери БД).
  `models` — ORM, `schemas` — DTO (Pydantic), `core` — конфігурація, безпека, DI.
- **Repository + Unit of Work** — `app/repositories/interfaces.py` (порти-ABC),
  `app/repositories/sqlalchemy.py` (реалізації), `app/repositories/unit_of_work.py`
  (`AbstractUnitOfWork`, `SqlAlchemyUnitOfWork`).
- **Dependency Injection** — `app/core/deps.py` (composition root через `Depends`);
  сервіси отримують залежності через конструктор.
- **SOLID**: SRP — кожен валідатор/декоратор/спостерігач відповідає за одне правило;
  OCP — нові стратегії, звіти, фільтри, спостерігачі додаються без зміни існуючого коду;
  LSP — усі стани/стратегії/декоратори взаємозамінні через спільний інтерфейс;
  ISP — вузькі протоколи `AvailabilityChecker`, `ReportDataSource`, `Clock`;
  DIP — сервіси залежать від `AbstractUnitOfWork`, портів репозиторіїв, `FileStorage`.
- **GRASP**: Information Expert (`User.change_bonus_balance`, `Booking.nights`,
  `PriceQuote.total`), Creator (`BookingBuilder`), Controller (`BookingFacade`),
  Low Coupling / High Cohesion (`BonusService` — уся логіка бонусного рахунку),
  Pure Fabrication (`BonusService`, `ReportFactory`, репозиторії, `LocalFileStorage`),
  Indirection (`Clock`, `deps.py`, `EventPublisher`), Polymorphism (стратегії, стани).
