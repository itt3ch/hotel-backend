# UML-діаграми класів системи

Документ містить UML-діаграми класів бекенду «Система управління готелем». Усі імена
класів, атрибутів і методів узято безпосередньо з коду в `app/` (опущено лише
приватні допоміжні методи та DTO-схеми Pydantic). Ролі учасників GoF-шаблонів
позначено стереотипами `<<Strategy>>`, `<<Decorator>>`, `<<State>>` тощо; детальний
опис шаблонів — у [PATTERNS.md](PATTERNS.md), варіанти використання — у
[USE_CASES.md](USE_CASES.md).

Діаграми записано у форматі Mermaid (GitHub відображає їх автоматично); PNG-копії
лежать у [`diagrams/`](diagrams/). Повна діаграма класів у PlantUML:
[`diagrams/class_diagram.puml`](diagrams/class_diagram.puml), окремо сутності
предметної області: [`diagrams/domain_entities.puml`](diagrams/domain_entities.puml).

Зміст:

0. [Загальна архітектура: шари та пакети](#0-загальна-архітектура-шари-та-пакети)
1. [Сутності предметної області (ORM)](#1-сутності-предметної-області-orm)
2. [Ціноутворення: Strategy + Decorator + Builder](#2-ціноутворення-strategy--decorator--builder)
3. [Бронювання: State, Chain of Responsibility, Observer, Facade](#3-бронювання-state-chain-of-responsibility-observer-facade)
4. [Звіти: Template Method + Factory Method](#4-звіти-template-method--factory-method)
5. [Каталог: Composite / Specification](#5-каталог-composite--specification)
6. [Репозиторії, Unit of Work, сервісний шар](#6-репозиторії-unit-of-work-сервісний-шар)
7. [Діаграма послідовності «Створення бронювання»](#7-діаграма-послідовності-створення-бронювання)

Умовні позначення Mermaid: `<|--` — успадкування, `<|..` — реалізація інтерфейсу,
`*--` — композиція, `o--` — агрегація, `-->` — асоціація (навігація), `..>` —
залежність (використання). Курсивом / `*` позначено абстрактні методи.

---

## 0. Загальна архітектура: шари та пакети

Застосовано багатошарову архітектуру з елементами «портів і адаптерів»: домен
(`app/domain`) не залежить від FastAPI та SQLAlchemy, сервіси працюють з абстракціями
репозиторіїв (DIP), а конкретні реалізації підставляє DI-контейнер `app/core/deps.py`.

<!-- diagram: class_layers -->
```mermaid
flowchart TB
    Client["Веб-клієнт (SPA) / Swagger UI"]

    subgraph API["app/api — REST-контролери"]
        R1["routers: auth, users, catalog, bookings"]
        R2["routers: admin_catalog, admin_operations, admin_reports"]
        ERR["errors: DomainError → HTTP-код"]
    end

    subgraph CORE["app/core — інфраструктура"]
        DEPS["deps.py (DI-контейнер, Depends)"]
        CFG["config.Settings «Singleton»"]
        SEC["security: PasswordHasher, TokenService"]
        DB["database: Database, Base"]
        CLK["clock: Clock, SystemClock"]
    end

    subgraph SRV["app/services — прикладні сервіси (use cases)"]
        FAC["BookingFacade «Facade»"]
        BB["BookingBuilder «Builder»"]
        OBS["observers «ConcreteObserver»"]
        OTH["AuthService, ProfileService, BonusService, CatalogService,<br/>AdminCatalogService, AdminUserService, AuditService,<br/>SettingsService, ReportService, DashboardService, FileStorage"]
    end

    subgraph DOM["app/domain — бізнес-логіка (без залежностей від фреймворків)"]
        PR["pricing: Strategy + Decorator + Builder"]
        BK["booking: State + Chain of Responsibility"]
        CT["catalog: Composite / Specification"]
        RP["reports: Template Method + Factory Method"]
        EV["events: Observer (EventPublisher)"]
        PL["policy: HotelPolicy, enums, exceptions"]
    end

    subgraph REPO["app/repositories — доступ до даних"]
        PORTS["interfaces: AbstractRepository та порти"]
        ADP["sqlalchemy: SqlAlchemy*Repository"]
        UOW["unit_of_work: AbstractUnitOfWork, SqlAlchemyUnitOfWork"]
        RDS["report_repository: SqlAlchemyReportDataSource"]
    end

    subgraph MOD["app/models — ORM-сутності SQLAlchemy"]
        ENT["User, Room, RoomCategory, Amenity, RoomPhoto, Service,<br/>Booking, BookingService, BonusTransaction, HotelSettings, AuditLog"]
    end

    SCH["app/schemas — Pydantic DTO"]
    SQL[("SQLite")]

    Client -->|HTTP/JSON, JWT| API
    API --> DEPS
    API --> SCH
    API --> SRV
    DEPS --> SRV
    DEPS --> UOW
    SRV --> DOM
    SRV --> PORTS
    SRV --> MOD
    UOW --> PORTS
    ADP -.->|реалізує| PORTS
    RDS -.->|реалізує ReportDataSource| RP
    BK -.->|AvailabilityChecker| PORTS
    ADP --> MOD
    MOD --> PL
    DB --> SQL
    ADP --> DB
```

---

## 1. Сутності предметної області (ORM)

Усі сутності успадковуються від `Base` (`DeclarativeBase` SQLAlchemy 2.x; на діаграмі
не показано, щоб не перевантажувати). Перелічення зберігаються в БД як рядки.
`BookingService` — це «знімок» послуги на момент бронювання (назва й ціна
копіюються), тому зміна прайсу не змінює старі бронювання. `AuditLog` посилається на
бронювання та актора без зовнішніх ключів (журнал не має блокувати видалення).

<!-- diagram: class_domain -->
```mermaid
classDiagram
    direction LR

    class User {
        +int id
        +str email
        +str password_hash
        +str full_name
        +str phone
        +str role
        +int bonus_balance
        +datetime created_at
        +is_admin() bool
        +change_bonus_balance(delta int) void
    }
    class RoomCategory {
        +int id
        +str code
        +str name
        +str description
    }
    class Amenity {
        +int id
        +str name
        +str icon
    }
    class Room {
        +int id
        +str number
        +str title
        +str description
        +int category_id
        +float price_per_night
        +int capacity
        +int floor
        +float area
        +bool is_active
        +amenity_ids() set~int~
        +main_photo_url() str
    }
    class RoomPhoto {
        +int id
        +int room_id
        +str url
        +int position
    }
    class Service {
        +int id
        +str name
        +str description
        +str category
        +float price
        +str pricing_type
        +bool is_active
    }
    class Booking {
        +int id
        +int user_id
        +int room_id
        +date check_in
        +date check_out
        +int guests
        +str status
        +float room_cost
        +float services_cost
        +float discount
        +int bonus_used
        +float total_price
        +int bonus_earned
        +datetime created_at
        +datetime updated_at
        +nights() int
    }
    class BookingService {
        +int id
        +int booking_id
        +int service_id
        +str name
        +str pricing_type
        +int quantity
        +float unit_price
        +float total
    }
    class BonusTransaction {
        +int id
        +int user_id
        +int booking_id
        +int amount
        +str type
        +str description
        +datetime created_at
    }
    class HotelSettings {
        +int id
        +float bonus_earn_percent
        +float max_bonus_payment_percent
        +int long_stay_min_nights
        +float long_stay_discount_percent
        +float weekend_markup_percent
        +int free_cancellation_hours
    }
    class AuditLog {
        +int id
        +str event
        +int booking_id
        +int actor_id
        +str message
        +datetime created_at
    }
    class HotelPolicy {
        <<ValueObject>>
        +float bonus_earn_percent
        +float max_bonus_payment_percent
        +int long_stay_min_nights
        +float long_stay_discount_percent
        +float weekend_markup_percent
        +int free_cancellation_hours
        +from_object(obj)$ HotelPolicy
    }

    class UserRole {
        <<enumeration>>
        CLIENT
        ADMIN
    }
    class BookingStatus {
        <<enumeration>>
        PENDING
        CONFIRMED
        CHECKED_IN
        COMPLETED
        CANCELLED
    }
    class ServiceCategory {
        <<enumeration>>
        MEAL
        TRANSFER
        SPA
        OTHER
    }
    class PricingType {
        <<enumeration>>
        PER_STAY
        PER_NIGHT
        PER_PERSON_NIGHT
    }
    class BonusTransactionType {
        <<enumeration>>
        EARN
        SPEND
        REFUND
        ADJUST
    }

    RoomCategory "1" -- "0..*" Room : category / rooms
    Room "0..*" -- "0..*" Amenity : room_amenities
    Room "1" *-- "0..*" RoomPhoto : photos
    User "1" -- "0..*" Booking : user / bookings
    Room "1" -- "0..*" Booking : room / bookings
    Booking "1" *-- "0..*" BookingService : services
    BookingService "0..*" --> "1" Service : service_id
    User "1" -- "0..*" BonusTransaction : bonus_transactions
    BonusTransaction "0..*" --> "0..1" Booking : booking_id
    AuditLog ..> Booking : booking_id
    AuditLog ..> User : actor_id
    HotelSettings ..> HotelPolicy : знімок у

    User ..> UserRole
    Booking ..> BookingStatus
    Service ..> ServiceCategory
    Service ..> PricingType
    BookingService ..> PricingType
    BonusTransaction ..> BonusTransactionType
```

---

## 2. Ціноутворення: Strategy + Decorator + Builder

`PriceQuoteBuilder` (Builder) крок за кроком збирає параметри й у `build_pipeline()`
будує ланцюжок декораторів над `RoomCostComponent`. Базовий компонент ціни ночі
обчислює через `NightPricingStrategy`, а `ServicesDecorator` бере стратегію для
кожного `pricing_type` з `ServicePricingRegistry`. Прикладний `BookingBuilder`
(розділ 3.4) делегує розрахунок саме цьому будівельнику.

<!-- diagram: class_pricing -->
```mermaid
classDiagram
    direction TB

    class PriceQuoteBuilder {
        <<Builder>>
        +HotelPolicy policy
        +NightPricingStrategy night_strategy
        +ServicePricingRegistry service_registry
        -date _check_in
        -date _check_out
        -int _guests
        -float _price_per_night
        -list~ServiceItem~ _services
        -int _bonus_requested
        -int _bonus_available
        +for_stay(check_in, check_out, guests) PriceQuoteBuilder
        +with_room_price(price_per_night) PriceQuoteBuilder
        +add_service(item) PriceQuoteBuilder
        +with_services(items) PriceQuoteBuilder
        +pay_with_bonus(requested, available) PriceQuoteBuilder
        +build_pipeline() PriceComponent
        +build() PriceQuote
    }

    class PriceComponent {
        <<Component>>
        +calculate(ctx StayContext)* PriceQuote
    }
    class RoomCostComponent {
        <<ConcreteComponent>>
        +NightPricingStrategy night_strategy
        +calculate(ctx) PriceQuote
    }
    class PriceDecorator {
        <<Decorator>>
        +PriceComponent inner
        +calculate(ctx) PriceQuote
        +apply(quote, ctx)* void
    }
    class ServicesDecorator {
        <<ConcreteDecorator>>
        +list~ServiceItem~ items
        +ServicePricingRegistry registry
        +apply(quote, ctx) void
    }
    class LongStayDiscountDecorator {
        <<ConcreteDecorator>>
        +int min_nights
        +float percent
        +apply(quote, ctx) void
    }
    class BonusPaymentDecorator {
        <<ConcreteDecorator>>
        +int requested
        +int available
        +float max_percent
        +max_payable(subtotal) int
        +apply(quote, ctx) void
    }

    class NightPricingStrategy {
        <<Strategy>>
        +price_night(base_price, night)* NightCharge
    }
    class BaseNightPricing {
        <<ConcreteStrategy>>
        +price_night(base_price, night) NightCharge
    }
    class WeekendMarkupPricing {
        <<ConcreteStrategy>>
        +frozenset WEEKEND_DAYS$
        +float markup_percent
        +price_night(base_price, night) NightCharge
    }

    class ServicePricingStrategy {
        <<Strategy>>
        +str unit_label
        +cost(item, nights, guests)* float
    }
    class PerStayPricing {
        <<ConcreteStrategy>>
        +cost(item, nights, guests) float
    }
    class PerNightPricing {
        <<ConcreteStrategy>>
        +cost(item, nights, guests) float
    }
    class PerPersonNightPricing {
        <<ConcreteStrategy>>
        +cost(item, nights, guests) float
    }
    class ServicePricingRegistry {
        <<Registry>>
        -dict _strategies
        +register(pricing_type, strategy) void
        +for_type(pricing_type) ServicePricingStrategy
    }

    class StayContext {
        <<ValueObject>>
        +date check_in
        +date check_out
        +int guests
        +float price_per_night
        +nights() int
    }
    class PriceQuote {
        <<Product>>
        +int nights
        +float room_cost
        +float services_cost
        +float discount
        +int bonus_used
        +int bonus_to_earn
        +list~PriceLine~ lines
        +list~ServiceCharge~ service_charges
        +subtotal() float
        +total() float
        +add_line(label, amount) void
        +as_dict() dict
    }
    class PriceLine {
        <<ValueObject>>
        +str label
        +float amount
    }
    class ServiceItem {
        <<ValueObject>>
        +int service_id
        +str name
        +float unit_price
        +str pricing_type
        +int quantity
    }
    class ServiceCharge {
        <<ValueObject>>
        +ServiceItem item
        +float total
    }
    class NightCharge {
        <<ValueObject>>
        +date night
        +float base
        +float surcharge
        +str surcharge_label
        +amount() float
    }
    class HotelPolicy {
        <<ValueObject>>
    }

    PriceComponent <|-- RoomCostComponent
    PriceComponent <|-- PriceDecorator
    PriceDecorator <|-- ServicesDecorator
    PriceDecorator <|-- LongStayDiscountDecorator
    PriceDecorator <|-- BonusPaymentDecorator
    PriceDecorator o--> "1" PriceComponent : inner

    NightPricingStrategy <|-- BaseNightPricing
    NightPricingStrategy <|-- WeekendMarkupPricing
    ServicePricingStrategy <|-- PerStayPricing
    ServicePricingStrategy <|-- PerNightPricing
    ServicePricingStrategy <|-- PerPersonNightPricing

    RoomCostComponent --> NightPricingStrategy : night_strategy
    ServicesDecorator --> ServicePricingRegistry : registry
    ServicePricingRegistry o--> "3..*" ServicePricingStrategy

    PriceQuoteBuilder --> HotelPolicy : policy
    PriceQuoteBuilder --> NightPricingStrategy : night_strategy_for(policy)
    PriceQuoteBuilder --> ServicePricingRegistry
    PriceQuoteBuilder ..> PriceComponent : створює ланцюжок
    PriceQuoteBuilder ..> PriceQuote : build()

    PriceComponent ..> StayContext
    PriceComponent ..> PriceQuote
    PriceQuote *-- "0..*" PriceLine
    PriceQuote *-- "0..*" ServiceCharge
    ServiceCharge --> ServiceItem
    NightPricingStrategy ..> NightCharge
    ServicePricingStrategy ..> ServiceItem
```

---

## 3. Бронювання: State, Chain of Responsibility, Observer, Facade

### 3.1. Життєвий цикл бронювання (State)

`BookingStateMachine` — контекст, який делегує рішення поточному об'єкту-стану. Стани —
спільні екземпляри (flyweight-реєстр `_STATES`, функція `state_of(status)`). Контекст
працює з будь-яким об'єктом, що має `status` і `check_in`, тобто з ORM-моделлю `Booking`.

<!-- diagram: class_booking_state -->
```mermaid
classDiagram
    direction TB

    class BookingStateMachine {
        <<Context>>
        +booking
        +state() BookingState
        +apply(action) tuple~str, str~
        +ensure_can_extend() void
        +client_cancel_allowed(now, check_in_hour, free_cancellation_hours) bool
        +allowed_actions(for_admin, now, check_in_hour, free_cancellation_hours) list~str~
    }
    class BookingState {
        <<State>>
        +str status$
        +dict transitions$
        +bool can_extend$
        +bool client_can_cancel$
        +can(action) bool
        +next_status(action) str
        +is_terminal() bool
        +admin_actions() list~str~
    }
    class PendingState {
        <<ConcreteState>>
        status = pending
        confirm → confirmed
        cancel → cancelled
        can_extend = True
        client_can_cancel = True
    }
    class ConfirmedState {
        <<ConcreteState>>
        status = confirmed
        check_in → checked_in
        cancel → cancelled
        can_extend = True
        client_can_cancel = True
    }
    class CheckedInState {
        <<ConcreteState>>
        status = checked_in
        complete → completed
        can_extend = True
    }
    class CompletedState {
        <<ConcreteState>>
        status = completed
    }
    class CancelledState {
        <<ConcreteState>>
        status = cancelled
    }
    class BookingAction {
        +str CONFIRM$
        +str CHECK_IN$
        +str COMPLETE$
        +str CANCEL$
        +str EXTEND$
        +tuple TRANSITIONS$
        +tuple ADMIN_ORDER$
        +dict LABELS$
    }
    class Booking {
        <<Entity>>
        +str status
        +date check_in
    }
    class TransitionNotAllowed {
        <<exception>>
    }

    BookingState <|-- PendingState
    BookingState <|-- ConfirmedState
    BookingState <|-- CheckedInState
    BookingState <|-- CompletedState
    BookingState <|-- CancelledState
    BookingStateMachine --> Booking : booking
    BookingStateMachine ..> BookingState : state_of(status)
    BookingState ..> BookingAction
    BookingState ..> TransitionNotAllowed : raises
```

Діаграма станів, що відповідає цим класам:

<!-- diagram: state_booking -->
```mermaid
stateDiagram-v2
    [*] --> pending : create()
    pending --> confirmed : confirm
    pending --> cancelled : cancel
    confirmed --> checked_in : check_in
    confirmed --> cancelled : cancel
    checked_in --> completed : complete
    completed --> [*]
    cancelled --> [*]
    pending --> pending : extend
    confirmed --> confirmed : extend
    checked_in --> checked_in : extend
```

### 3.2. Валідація бронювання (Chain of Responsibility)

Фабрики `create_booking_chain(checker)` та `extend_booking_chain(checker)` збирають
різні ланцюжки з тих самих обробників (`build_chain(*validators)`):

- створення: `DatesValidator → RoomActiveValidator → CapacityValidator → AvailabilityValidator → BonusValidator`;
- продовження: `ExtensionDatesValidator → AvailabilityValidator`.

`AvailabilityChecker` — порт (Protocol), який структурно реалізує `BookingRepository`.

<!-- diagram: class_booking_chain -->
```mermaid
classDiagram
    direction TB

    class BookingValidator {
        <<Handler>>
        -BookingValidator _next
        +set_next(nxt) BookingValidator
        +validate(ctx) void
        +check(ctx)* void
    }
    class DatesValidator {
        <<ConcreteHandler>>
        +check(ctx) void
    }
    class ExtensionDatesValidator {
        <<ConcreteHandler>>
        +check(ctx) void
    }
    class RoomActiveValidator {
        <<ConcreteHandler>>
        +check(ctx) void
    }
    class CapacityValidator {
        <<ConcreteHandler>>
        +check(ctx) void
    }
    class AvailabilityValidator {
        <<ConcreteHandler>>
        +AvailabilityChecker checker
        +check(ctx) void
    }
    class BonusValidator {
        <<ConcreteHandler>>
        +check(ctx) void
    }
    class BookingValidationContext {
        <<Request>>
        +int room_id
        +int room_capacity
        +bool room_is_active
        +date check_in
        +date check_out
        +int guests
        +date today
        +int requested_bonus
        +int bonus_balance
        +bool is_authenticated
        +int exclude_booking_id
        +date previous_check_out
        +int max_nights
        +int approved_bonus
        +availability_from() date
    }
    class AvailabilityChecker {
        <<interface>>
        +has_overlap(room_id, check_in, check_out, exclude_booking_id) bool
    }
    class BookingRepository {
        <<interface>>
        +has_overlap(room_id, check_in, check_out, exclude_booking_id) bool
    }
    class ValidationFailed {
        <<exception>>
    }
    class Conflict {
        <<exception>>
    }

    BookingValidator <|-- DatesValidator
    BookingValidator <|-- ExtensionDatesValidator
    BookingValidator <|-- RoomActiveValidator
    BookingValidator <|-- CapacityValidator
    BookingValidator <|-- AvailabilityValidator
    BookingValidator <|-- BonusValidator
    BookingValidator o--> "0..1" BookingValidator : _next
    BookingValidator ..> BookingValidationContext
    AvailabilityValidator --> AvailabilityChecker : checker
    AvailabilityChecker <|.. BookingRepository
    BookingValidator ..> ValidationFailed : raises
    AvailabilityValidator ..> Conflict : raises
```

### 3.3. Доменні події (Observer)

`EventPublisher` (Subject) зберігає підписників за типом події (`listens_to`).
Новий публікатор зі стандартним набором спостерігачів створює
`build_event_publisher(uow)` — на кожну одиницю роботи (HTTP-запит).

<!-- diagram: class_booking_observer -->
```mermaid
classDiagram
    direction TB

    class EventPublisher {
        <<Subject>>
        -dict _observers
        +subscribe(observer) void
        +unsubscribe(observer) void
        +publish(event DomainEvent) void
    }
    class EventObserver {
        <<Observer>>
        +tuple listens_to$
        +handle(event DomainEvent)* void
    }
    class BonusSpendObserver {
        <<ConcreteObserver>>
        +BonusService bonuses
        +handle(event) void
    }
    class BonusAccrualObserver {
        <<ConcreteObserver>>
        +BonusService bonuses
        +handle(event) void
    }
    class BonusRefundObserver {
        <<ConcreteObserver>>
        +BonusService bonuses
        +handle(event) void
    }
    class AuditLogObserver {
        <<ConcreteObserver>>
        +AbstractUnitOfWork uow
        +describe(event)$ str
        +handle(event) void
    }
    class DomainEvent {
        <<Event>>
        +int booking_id
        +int user_id
        +int actor_id
        +datetime occurred_at
        +name() str
    }
    class BookingCreated {
        +str room_number
        +float total_price
        +int bonus_used
    }
    class BookingStatusChanged {
        +str old_status
        +str new_status
        +int bonus_used
        +int bonus_earned
    }
    class BookingExtended {
        +date old_check_out
        +date new_check_out
        +float old_total
        +float new_total
        +int bonus_delta
    }
    class BonusService {
        +AbstractUnitOfWork uow
        +post(user_id, amount, tx_type, description, booking_id) BonusTransaction
        +earn(user_id, amount, booking_id, description) void
        +spend(user_id, amount, booking_id, description) void
        +refund(user_id, amount, booking_id, description) void
        +adjust(user_id, amount, description) User
        +history(user_id) tuple
    }
    class AuditLog {
        <<Entity>>
    }

    EventObserver <|-- BonusSpendObserver
    EventObserver <|-- BonusAccrualObserver
    EventObserver <|-- BonusRefundObserver
    EventObserver <|-- AuditLogObserver
    EventPublisher o--> "0..*" EventObserver : _observers
    EventPublisher ..> DomainEvent : publish
    DomainEvent <|-- BookingCreated
    DomainEvent <|-- BookingStatusChanged
    DomainEvent <|-- BookingExtended
    BonusSpendObserver ..> BookingCreated : listens_to
    BonusSpendObserver ..> BookingExtended : listens_to
    BonusAccrualObserver ..> BookingStatusChanged : listens_to
    BonusRefundObserver ..> BookingStatusChanged : listens_to
    AuditLogObserver ..> DomainEvent : listens_to all
    BonusSpendObserver --> BonusService
    BonusAccrualObserver --> BonusService
    BonusRefundObserver --> BonusService
    AuditLogObserver ..> AuditLog : creates
```

### 3.4. Фасад бронювання та Builder бронювання

`BookingFacade` — єдина точка входу для роутерів бронювання (GoF Facade, GRASP
Controller). Він не містить бізнес-правил сам, а координує підсистеми з розділів
2–3. `BookingBuilder` (GoF Builder, GRASP Creator) створює агрегат `Booking` разом з
рядками `BookingService`, делегуючи ціну `PriceQuoteBuilder`.

<!-- diagram: class_booking_facade -->
```mermaid
classDiagram
    direction LR

    class BookingFacade {
        <<Facade>>
        +AbstractUnitOfWork uow
        +EventPublisher publisher
        +Clock clock
        +int check_in_hour
        -ChainFactory _create_chain
        -ChainFactory _extend_chain
        +quote(request, user) PriceQuote
        +get(booking_id, actor) Booking
        +list_for_user(user) list~Booking~
        +search(status, date_from, date_to, text) list~Booking~
        +create(request, user) Booking
        +cancel(booking_id, actor) Booking
        +admin_action(booking_id, action, admin) Booking
        +extend_quote(booking_id, new_check_out, actor) PriceQuote
        +extend(booking_id, new_check_out, actor) Booking
        +present(booking, admin_view) BookingOut
        -_prepare(request, user) BookingBuilder
        -_change_status(booking, action, actor) Booking
        -_extension_quote(booking, new_check_out) PriceQuote
    }
    class BookingBuilder {
        <<Builder>>
        +HotelPolicy policy
        +ServicePricingRegistry service_registry
        -User _user
        -Room _room
        -date _check_in
        -date _check_out
        -int _guests
        -list~ServiceItem~ _services
        -int _bonus_requested
        -int _bonus_available
        +for_user(user) BookingBuilder
        +for_room(room) BookingBuilder
        +stay(check_in, check_out, guests) BookingBuilder
        +add_service(service, quantity) BookingBuilder
        +add_service_item(item) BookingBuilder
        +pay_with_bonus(requested, available) BookingBuilder
        +quote() PriceQuote
        +build() Booking
    }
    class PriceQuoteBuilder {
        <<Builder>>
    }
    class BookingValidator {
        <<Handler>>
    }
    class BookingValidationContext
    class BookingStateMachine {
        <<Context>>
    }
    class EventPublisher {
        <<Subject>>
    }
    class AbstractUnitOfWork {
        <<UnitOfWork>>
    }
    class Clock {
        <<interface>>
        +today() date
        +now() datetime
    }
    class HotelPolicy {
        <<ValueObject>>
    }
    class Booking {
        <<Entity>>
    }
    class BookingService {
        <<Entity>>
    }
    class BookingRequest {
        <<DTO>>
        +int room_id
        +date check_in
        +date check_out
        +int guests
        +list services
        +int use_bonus
    }
    class BookingOut {
        <<DTO>>
    }

    BookingFacade --> AbstractUnitOfWork : uow
    BookingFacade --> EventPublisher : publisher
    BookingFacade --> Clock : clock
    BookingFacade ..> BookingValidator : create_booking_chain / extend_booking_chain
    BookingFacade ..> BookingValidationContext
    BookingFacade ..> BookingBuilder : creates
    BookingFacade ..> BookingStateMachine : creates
    BookingFacade ..> HotelPolicy : from_object(settings)
    BookingFacade ..> BookingRequest
    BookingFacade ..> BookingOut : present()
    BookingBuilder --> HotelPolicy
    BookingBuilder ..> PriceQuoteBuilder : quote()
    BookingBuilder ..> Booking : build()
    BookingBuilder ..> BookingService : apply_quote()
    Booking *-- BookingService
```

---

## 4. Звіти: Template Method + Factory Method

`BaseReport.generate()` — шаблонний метод `validate → collect → aggregate → format`;
`collect` і `aggregate` абстрактні, `validate` і `format` — хуки зі стандартною
реалізацією. `ReportFactory.create(report_type, source)` — фабричний метод, що за
кодом звіту обирає підклас із реєстру. Дані надходять через порт `ReportDataSource`
у вигляді простих записів (`RoomRecord`, `BookingRecord`, `CustomerRecord`), тому звіти
не залежать від ORM.

<!-- diagram: class_reports -->
```mermaid
classDiagram
    direction TB

    class ReportService {
        <<Client>>
        +ReportDataSource source
        +ReportFactory factory
        +Clock clock
        +generate(report_type, params) dict
    }
    class DashboardService {
        +AbstractUnitOfWork uow
        +ReportService reports
        +Clock clock
        +summary() dict
    }
    class ReportFactory {
        <<Creator>>
        -dict _registry
        +register(report_cls) void
        +available() list~str~
        +create(report_type, source) BaseReport
    }
    class BaseReport {
        <<AbstractClass>>
        +str code$
        +str title$
        +ReportDataSource source
        +generate(params) dict
        +validate(params) ReportParams
        +collect(params)* Any
        +aggregate(data, params)* dict
        +format(aggregated, params) dict
    }
    class OccupancyReport {
        <<ConcreteProduct>>
        code = occupancy
        +validate(params) ReportParams
        +collect(params) Any
        +aggregate(data, params) dict
    }
    class RevenueReport {
        <<ConcreteProduct>>
        code = revenue
        +validate(params) ReportParams
        +collect(params) list~BookingRecord~
        +aggregate(data, params) dict
        +format(aggregated, params) dict
    }
    class CategoryPopularityReport {
        <<ConcreteProduct>>
        code = category-popularity
        +validate(params) ReportParams
        +collect(params) Any
        +aggregate(data, params) dict
    }
    class RegularCustomersReport {
        <<ConcreteProduct>>
        code = regular-customers
        +validate(params) ReportParams
        +collect(params) Any
        +aggregate(data, params) dict
    }
    class ReportDataSource {
        <<interface>>
        +rooms() list~RoomRecord~
        +categories() list~str~
        +bookings(statuses, date_from, date_to) list~BookingRecord~
        +customers() list~CustomerRecord~
    }
    class SqlAlchemyReportDataSource {
        <<Adapter>>
        +Session session
        +rooms() list~RoomRecord~
        +categories() list~str~
        +bookings(statuses, date_from, date_to) list~BookingRecord~
        +customers() list~CustomerRecord~
    }
    class ReportParams {
        <<ValueObject>>
        +date today
        +date date_from
        +date date_to
        +int year
        +int min_bookings
    }
    class RoomRecord {
        <<ValueObject>>
        +int id
        +str number
        +str category
        +bool is_active
    }
    class BookingRecord {
        <<ValueObject>>
        +int id
        +int user_id
        +int room_id
        +str category
        +date check_in
        +date check_out
        +str status
        +float total_price
        +nights() int
    }
    class CustomerRecord {
        <<ValueObject>>
        +int user_id
        +str full_name
        +str email
        +str phone
        +int bonus_balance
    }

    BaseReport <|-- OccupancyReport
    BaseReport <|-- RevenueReport
    BaseReport <|-- CategoryPopularityReport
    BaseReport <|-- RegularCustomersReport
    ReportFactory o--> "4..*" BaseReport : _registry (класи)
    ReportFactory ..> BaseReport : create()
    ReportService --> ReportFactory
    ReportService --> ReportDataSource
    ReportService ..> BaseReport : generate()
    DashboardService --> ReportService
    BaseReport --> ReportDataSource : source
    BaseReport ..> ReportParams
    ReportDataSource <|.. SqlAlchemyReportDataSource
    ReportDataSource ..> RoomRecord
    ReportDataSource ..> BookingRecord
    ReportDataSource ..> CustomerRecord
```

---

## 5. Каталог: Composite / Specification

Кожен критерій фільтра — листок `RoomSpecification`; `AndSpecification`,
`OrSpecification`, `NotSpecification` — композити, з якими клієнт працює так само, як
з одиничним критерієм (оператори `&`, `|`, `~`). `RoomFilterBuilder` перетворює
параметри запиту на дерево специфікацій з коренем `AndSpecification([ActiveRoom()])`.
`RoomLike` — структурний протокол, якому відповідає ORM-модель `Room`.

<!-- diagram: class_catalog -->
```mermaid
classDiagram
    direction TB

    class CatalogService {
        <<Client>>
        +AbstractUnitOfWork uow
        +Clock clock
        +categories() list~RoomCategory~
        +amenities() list~Amenity~
        +active_services() list~Service~
        +search_rooms(params RoomFilterParams) list~Room~
        +get_room(room_id, include_inactive) Room
        +booked_dates(room_id) list~Booking~
    }
    class RoomFilterBuilder {
        <<Builder>>
        -AndSpecification _root
        +category(category_id) RoomFilterBuilder
        +price(min_price, max_price) RoomFilterBuilder
        +guests(guests) RoomFilterBuilder
        +amenities(amenity_ids) RoomFilterBuilder
        +available(check_in, check_out, busy_lookup) RoomFilterBuilder
        +build() RoomSpecification
    }
    class RoomSpecification {
        <<Component>>
        +is_satisfied_by(room RoomLike)* bool
        +and(other) AndSpecification
        +or(other) OrSpecification
        +invert() NotSpecification
        +filter(rooms) list
    }
    class AnyRoom {
        <<Leaf>>
    }
    class ActiveRoom {
        <<Leaf>>
    }
    class PriceRange {
        <<Leaf>>
        +float min_price
        +float max_price
    }
    class MinCapacity {
        <<Leaf>>
        +int guests
    }
    class InCategory {
        <<Leaf>>
        +int category_id
    }
    class HasAllAmenities {
        <<Leaf>>
        +set~int~ amenity_ids
    }
    class AvailableRoom {
        <<Leaf>>
        +set~int~ busy_room_ids
    }
    class AndSpecification {
        <<Composite>>
        +list~RoomSpecification~ children
        +add(spec) AndSpecification
        +is_satisfied_by(room) bool
    }
    class OrSpecification {
        <<Composite>>
        +list~RoomSpecification~ children
        +is_satisfied_by(room) bool
    }
    class NotSpecification {
        <<Composite>>
        +RoomSpecification inner
        +is_satisfied_by(room) bool
    }
    class RoomLike {
        <<interface>>
        +int id
        +float price_per_night
        +int capacity
        +int category_id
        +bool is_active
        +amenity_ids() set~int~
    }
    class Room {
        <<Entity>>
    }

    RoomSpecification <|-- AnyRoom
    RoomSpecification <|-- ActiveRoom
    RoomSpecification <|-- PriceRange
    RoomSpecification <|-- MinCapacity
    RoomSpecification <|-- InCategory
    RoomSpecification <|-- HasAllAmenities
    RoomSpecification <|-- AvailableRoom
    RoomSpecification <|-- AndSpecification
    RoomSpecification <|-- OrSpecification
    RoomSpecification <|-- NotSpecification
    AndSpecification o--> "0..*" RoomSpecification : children
    OrSpecification o--> "0..*" RoomSpecification : children
    NotSpecification o--> "1" RoomSpecification : inner
    RoomSpecification ..> RoomLike
    RoomLike <|.. Room
    RoomFilterBuilder --> AndSpecification : _root
    CatalogService ..> RoomFilterBuilder : creates
    CatalogService ..> RoomSpecification : filter()
```

> У коді оператори реалізовано магічними методами `__and__`, `__or__`, `__invert__`;
> на діаграмі вони підписані без підкреслень.

---

## 6. Репозиторії, Unit of Work, сервісний шар

### 6.1. Репозиторії та Unit of Work

Сервіси залежать лише від абстракцій (`AbstractUnitOfWork` і портів у
`repositories/interfaces.py`) — принцип інверсії залежностей. `SqlAlchemyUnitOfWork`
у `__enter__` відкриває сесію й створює всі репозиторії над нею, тому зміни кількох
агрегатів фіксуються однією транзакцією (`commit()` / `rollback()`).

<!-- diagram: class_repositories -->
```mermaid
classDiagram
    direction TB

    class AbstractRepository~T~ {
        <<interface>>
        +get(entity_id)* T
        +list()* list~T~
        +add(entity)* T
        +delete(entity)* void
    }
    class UserRepository {
        <<interface>>
        +get_by_email(email)* User
        +search(query)* list~User~
        +count_clients()* int
    }
    class CategoryRepository {
        <<interface>>
        +get_by_code(code)* RoomCategory
        +rooms_count(category_id)* int
    }
    class AmenityRepository {
        <<interface>>
        +get_many(ids)* list~Amenity~
    }
    class RoomRepository {
        <<interface>>
        +list_active()* list~Room~
        +get_by_number(number)* Room
        +get_photo(photo_id)* RoomPhoto
        +delete_photo(photo)* void
    }
    class ServiceRepository {
        <<interface>>
        +list_active()* list~Service~
        +get_many(ids)* list~Service~
        +is_used(service_id)* bool
    }
    class BookingRepository {
        <<interface>>
        +has_overlap(room_id, check_in, check_out, exclude_booking_id)* bool
        +busy_room_ids(check_in, check_out)* set~int~
        +list_for_user(user_id)* list~Booking~
        +search(status, date_from, date_to, text)* list~Booking~
        +upcoming_for_room(room_id, today)* list~Booking~
        +count_for_room(room_id)* int
        +count_by_status(statuses)* int
        +user_stats()* dict
    }
    class BonusTransactionRepository {
        <<interface>>
        +list_for_user(user_id)* list~BonusTransaction~
    }
    class AuditLogRepository {
        <<interface>>
        +latest(limit)* list~AuditLog~
    }
    class SettingsRepository {
        <<interface>>
        +get()* HotelSettings
    }
    class SqlAlchemyRepository~T~ {
        <<Adapter>>
        +type model
        +Session session
        +get(entity_id) T
        +list() list~T~
        +add(entity) T
        +delete(entity) void
    }
    class SqlAlchemyBookingRepository {
        <<Adapter>>
    }
    class SqlAlchemyRoomRepository {
        <<Adapter>>
    }
    class SqlAlchemyUserRepository {
        <<Adapter>>
    }
    class OtherSqlAlchemyRepositories {
        <<Adapter>>
        SqlAlchemyCategoryRepository
        SqlAlchemyAmenityRepository
        SqlAlchemyServiceRepository
        SqlAlchemyBonusTransactionRepository
        SqlAlchemyAuditLogRepository
        SqlAlchemySettingsRepository
    }
    class AbstractUnitOfWork {
        <<UnitOfWork>>
        +UserRepository users
        +CategoryRepository categories
        +AmenityRepository amenities
        +RoomRepository rooms
        +ServiceRepository services
        +BookingRepository bookings
        +BonusTransactionRepository bonus_transactions
        +AuditLogRepository audit_log
        +SettingsRepository settings
        +ReportDataSource reports
        +enter() AbstractUnitOfWork
        +exit(exc_type, exc, tb) void
        +commit()* void
        +rollback()* void
        +flush()* void
        +refresh(entity)* void
    }
    class SqlAlchemyUnitOfWork {
        -sessionmaker _session_factory
        +Session session
        +enter() SqlAlchemyUnitOfWork
        +exit(exc_type, exc, tb) void
        +commit() void
        +rollback() void
        +flush() void
        +refresh(entity) void
    }
    class Database {
        +Engine engine
        +sessionmaker session_factory
        +create_all() void
        +drop_all() void
    }
    class ReportDataSource {
        <<interface>>
    }
    class SqlAlchemyReportDataSource {
        <<Adapter>>
    }

    AbstractRepository <|-- UserRepository
    AbstractRepository <|-- CategoryRepository
    AbstractRepository <|-- AmenityRepository
    AbstractRepository <|-- RoomRepository
    AbstractRepository <|-- ServiceRepository
    AbstractRepository <|-- BookingRepository
    AbstractRepository <|-- BonusTransactionRepository
    AbstractRepository <|-- AuditLogRepository

    SqlAlchemyRepository <|-- SqlAlchemyBookingRepository
    SqlAlchemyRepository <|-- SqlAlchemyRoomRepository
    SqlAlchemyRepository <|-- SqlAlchemyUserRepository
    SqlAlchemyRepository <|-- OtherSqlAlchemyRepositories
    BookingRepository <|.. SqlAlchemyBookingRepository
    RoomRepository <|.. SqlAlchemyRoomRepository
    UserRepository <|.. SqlAlchemyUserRepository
    ReportDataSource <|.. SqlAlchemyReportDataSource

    AbstractUnitOfWork <|-- SqlAlchemyUnitOfWork
    AbstractUnitOfWork o--> UserRepository
    AbstractUnitOfWork o--> RoomRepository
    AbstractUnitOfWork o--> BookingRepository
    AbstractUnitOfWork o--> SettingsRepository
    AbstractUnitOfWork o--> ReportDataSource
    SqlAlchemyUnitOfWork ..> SqlAlchemyRepository : створює в enter()
    SqlAlchemyUnitOfWork ..> SqlAlchemyReportDataSource : створює
    Database ..> SqlAlchemyUnitOfWork : session_factory
```

> `__enter__` / `__exit__` позначено як `enter()` / `exit()`. На діаграмі агрегація
> `AbstractUnitOfWork` показана лише для частини репозиторіїв; повний перелік — в
> атрибутах класу. `OtherSqlAlchemyRepositories` — згорнуте позначення шести
> аналогічних адаптерів (окремого такого класу в коді немає); кожен з них
> реалізує відповідний порт (`SqlAlchemySettingsRepository` успадковується
> безпосередньо від `SettingsRepository`, без `SqlAlchemyRepository`).

### 6.2. Сервісний шар та інфраструктура

Сервіси створюються DI-контейнером (`app/core/deps.py`, функції `get_*_service`) на
кожен запит і отримують `AbstractUnitOfWork`. `Settings` — Singleton (`get_settings()`
з `lru_cache(maxsize=1)`).

<!-- diagram: class_services -->
```mermaid
classDiagram
    direction LR

    class AbstractUnitOfWork {
        <<UnitOfWork>>
    }
    class AuthService {
        +AbstractUnitOfWork uow
        +PasswordHasher hasher
        +TokenService tokens
        +register(email, password, full_name, phone) tuple
        +login(email, password) tuple
        +user_from_token(token) User
    }
    class ProfileService {
        +update(user, full_name, phone) User
    }
    class BonusService {
        <<PureFabrication>>
        +post(user_id, amount, tx_type, description, booking_id) BonusTransaction
        +earn(...) void
        +spend(...) void
        +refund(...) void
        +adjust(user_id, amount, description) User
        +history(user_id) tuple
    }
    class CatalogService {
        +search_rooms(params) list~Room~
        +get_room(room_id, include_inactive) Room
        +booked_dates(room_id) list~Booking~
    }
    class AdminCatalogService {
        +FileStorage storage
        +create_room(data) Room
        +update_room(room_id, data) Room
        +delete_room(room_id) void
        +add_photo_url(room_id, url) RoomPhoto
        +upload_photo(room_id, filename, content) RoomPhoto
        +delete_photo(photo_id) void
        +create_category(data) RoomCategory
        +create_amenity(data) Amenity
        +create_service(data) Service
        ...update / delete()
    }
    class AdminUserService {
        +BonusService bonuses
        +list_users(search) list~AdminUserOut~
        +adjust_bonus(user_id, amount, description) User
    }
    class AuditService {
        +latest(limit) list~AuditLog~
    }
    class SettingsService {
        +current() HotelSettings
        +policy() HotelPolicy
        +update(values) HotelSettings
    }
    class ReportService {
        +generate(report_type, params) dict
    }
    class DashboardService {
        +summary() dict
    }
    class BookingFacade {
        <<Facade>>
    }
    class FileStorage {
        <<interface>>
        +save(filename, content)* str
        +delete(url)* void
    }
    class LocalFileStorage {
        +Path directory
        +str url_prefix
        +int max_bytes
        +save(filename, content) str
        +delete(url) void
    }
    class PasswordHasher {
        +int iterations
        +hash(password) str
        +verify(password, encoded) bool
    }
    class TokenService {
        +str secret
        +str algorithm
        +int expire_minutes
        +create(user_id, role) str
        +decode_user_id(token) int
    }
    class Clock {
        <<interface>>
        +today() date
        +now() datetime
    }
    class SystemClock {
        +today() date
        +now() datetime
    }
    class Settings {
        <<Singleton>>
        +str database_url
        +str jwt_secret
        +int access_token_expire_minutes
        +int check_in_hour
        +bool auto_seed
        +upload_dir() Path
    }

    AuthService --> AbstractUnitOfWork
    ProfileService --> AbstractUnitOfWork
    BonusService --> AbstractUnitOfWork
    CatalogService --> AbstractUnitOfWork
    AdminCatalogService --> AbstractUnitOfWork
    AdminUserService --> AbstractUnitOfWork
    AuditService --> AbstractUnitOfWork
    SettingsService --> AbstractUnitOfWork
    DashboardService --> AbstractUnitOfWork
    BookingFacade --> AbstractUnitOfWork

    AuthService --> PasswordHasher
    AuthService --> TokenService
    AdminCatalogService --> FileStorage
    FileStorage <|.. LocalFileStorage
    AdminUserService --> BonusService
    DashboardService --> ReportService
    CatalogService --> Clock
    ReportService --> Clock
    BookingFacade --> Clock
    Clock <|.. SystemClock
    Settings ..> TokenService : jwt_secret
    Settings ..> LocalFileStorage : upload_dir
```

---

## 7. Діаграма послідовності «Створення бронювання»

Показує, як шаблони співпрацюють в одному сценарії `POST /api/bookings`
(Facade → Chain of Responsibility → Builder → Strategy/Decorator → State → Observer →
Unit of Work).

<!-- diagram: sequence_create_booking -->
```mermaid
sequenceDiagram
    autonumber
    actor C as Клієнт
    participant R as bookings router
    participant D as deps (DI)
    participant F as BookingFacade «Facade»
    participant U as SqlAlchemyUnitOfWork
    participant V as BookingValidator chain «CoR»
    participant BB as BookingBuilder «Builder»
    participant PB as PriceQuoteBuilder «Builder»
    participant P as PriceComponent chain «Decorator»
    participant S as Night/Service strategies «Strategy»
    participant E as EventPublisher «Subject»
    participant O as Observers «Observer»
    participant M as BookingStateMachine «State»

    C->>R: POST /api/bookings (BookingRequest, JWT)
    R->>D: get_current_user(), get_booking_facade()
    D->>U: enter() — відкрити сесію, створити репозиторії
    D->>E: build_event_publisher(uow) — підписати 4 спостерігачі
    D-->>R: BookingFacade(uow, publisher, clock)
    R->>F: create(request, user)

    F->>U: rooms.get(room_id)
    F->>V: create_booking_chain(uow.bookings).validate(ctx)
    Note over V: DatesValidator → RoomActiveValidator → CapacityValidator<br/>→ AvailabilityValidator → BonusValidator
    V->>U: bookings.has_overlap(room, check_in, check_out)
    V-->>F: ok, ctx.approved_bonus
    alt порушено правило
        V-->>R: ValidationFailed (400) / Conflict (409)
    end

    F->>U: settings.get() → HotelPolicy.from_object()
    F->>U: services.get_many(ids)
    F->>BB: BookingBuilder(policy).for_user().for_room().stay().add_service()*.pay_with_bonus()
    F->>BB: build()
    BB->>PB: for_stay().with_room_price().with_services().pay_with_bonus().build()
    PB->>PB: build_pipeline(): RoomCost → Services → LongStayDiscount → BonusPayment
    PB->>P: calculate(StayContext)
    P->>S: price_night() для кожної ночі, cost() для кожної послуги
    S-->>P: NightCharge / сума послуги
    P-->>PB: PriceQuote (lines, room_cost, services_cost, discount, bonus_used)
    PB-->>BB: PriceQuote + bonus_to_earn
    BB-->>F: Booking(status = pending) + BookingService[] (apply_quote)

    F->>U: bookings.add(booking) — flush, отримати id
    F->>E: publish(BookingCreated)
    E->>O: BonusSpendObserver.handle() → BonusService.spend()
    O->>U: user.change_bonus_balance(-n), bonus_transactions.add()
    E->>O: AuditLogObserver.handle()
    O->>U: audit_log.add(AuditLog)
    F->>U: commit() — одна транзакція
    F-->>R: Booking

    R->>F: present(booking, admin_view=false)
    F->>M: allowed_actions(now, check_in_hour, free_cancellation_hours)
    M-->>F: [cancel, extend]
    F-->>R: BookingOut
    R-->>C: 201 Created (BookingOut)
```
