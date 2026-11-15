"""Booking use cases behind a single entry point.

Pattern: Facade — routers talk to ``BookingFacade`` only. Internally it
orchestrates the subsystems:

    BookingBuilder (Builder)
      → validation chain (Chain of Responsibility)
      → PriceQuoteBuilder → Decorator pipeline + pricing Strategies
      → BookingStateMachine (State)
      → EventPublisher → observers (Observer: bonuses, audit)
      → repositories + Unit of Work (persistence)

GRASP Controller: it is the use-case controller for the booking system events
("create booking", "cancel", "extend", "admin action").
"""
from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Sequence
from datetime import date

from app.core.clock import Clock
from app.domain.booking.states import BookingAction, BookingStateMachine
from app.domain.booking.validation import (
    AvailabilityChecker,
    BookingValidationContext,
    BookingValidator,
    create_booking_chain,
    extend_booking_chain,
)
from app.domain.events import BookingCreated, BookingExtended, BookingStatusChanged, EventPublisher
from app.domain.exceptions import Forbidden, NotFound, TransitionNotAllowed, ValidationFailed
from app.domain.policy import HotelPolicy
from app.domain.pricing import PriceQuote, ServiceItem
from app.models import Booking, Room, Service, User
from app.repositories.unit_of_work import AbstractUnitOfWork
from app.schemas.booking import BookingOut, BookingServiceOut, RoomShort
from app.schemas.booking import BookingRequest
from app.schemas.user import UserShort
from app.services.booking_builder import BookingBuilder, apply_quote

ChainFactory = Callable[[AvailabilityChecker], BookingValidator]


class BookingFacade:
    """Pattern: Facade — simplified interface to the booking subsystem."""

    def __init__(
        self,
        uow: AbstractUnitOfWork,
        publisher: EventPublisher,
        clock: Clock,
        check_in_hour: int = 14,
        create_chain: ChainFactory = create_booking_chain,
        extend_chain: ChainFactory = extend_booking_chain,
    ) -> None:
        self.uow = uow
        self.publisher = publisher
        self.clock = clock
        self.check_in_hour = check_in_hour
        self._create_chain = create_chain
        self._extend_chain = extend_chain

    # ------------------------------------------------------------ helpers
    def _policy(self) -> HotelPolicy:
        return HotelPolicy.from_object(self.uow.settings.get())

    def _room(self, room_id: int) -> Room:
        room = self.uow.rooms.get(room_id)
        if room is None:
            raise NotFound("Номер не знайдено")
        return room

    def _booking(self, booking_id: int) -> Booking:
        booking = self.uow.bookings.get(booking_id)
        if booking is None:
            raise NotFound("Бронювання не знайдено")
        return booking

    def _owned_booking(self, booking_id: int, actor: User) -> Booking:
        booking = self._booking(booking_id)
        if booking.user_id != actor.id and not actor.is_admin:
            raise Forbidden("Немає доступу до цього бронювання")
        return booking

    def _resolve_services(self, request: BookingRequest) -> list[tuple[Service, int]]:
        quantities: OrderedDict[int, int] = OrderedDict()
        for selection in request.services:
            quantities[selection.service_id] = quantities.get(selection.service_id, 0) + selection.quantity
        services = {s.id: s for s in self.uow.services.get_many(quantities.keys())}
        resolved: list[tuple[Service, int]] = []
        for service_id, quantity in quantities.items():
            service = services.get(service_id)
            if service is None or not service.is_active:
                raise ValidationFailed(f"Послуга #{service_id} недоступна")
            resolved.append((service, quantity))
        return resolved

    def _prepare(self, request: BookingRequest, user: User | None) -> BookingBuilder:
        """Validate the request with the chain and return a configured builder."""
        room = self._room(request.room_id)
        ctx = BookingValidationContext(
            room_id=room.id,
            room_capacity=room.capacity,
            room_is_active=room.is_active,
            check_in=request.check_in,
            check_out=request.check_out,
            guests=request.guests,
            today=self.clock.today(),
            requested_bonus=request.use_bonus,
            bonus_balance=user.bonus_balance if user else 0,
            is_authenticated=user is not None,
        )
        self._create_chain(self.uow.bookings).validate(ctx)

        builder = (
            BookingBuilder(self._policy())
            .for_user(user)
            .for_room(room)
            .stay(request.check_in, request.check_out, request.guests)
        )
        for service, quantity in self._resolve_services(request):
            builder.add_service(service, quantity)
        return builder.pay_with_bonus(ctx.approved_bonus, ctx.approved_bonus)

    # ------------------------------------------------------------ queries
    def quote(self, request: BookingRequest, user: User | None) -> PriceQuote:
        return self._prepare(request, user).quote()

    def get(self, booking_id: int, actor: User) -> Booking:
        return self._owned_booking(booking_id, actor)

    def list_for_user(self, user: User) -> Sequence[Booking]:
        return self.uow.bookings.list_for_user(user.id)

    def search(
        self, status: str | None, date_from: date | None, date_to: date | None, text: str | None
    ) -> Sequence[Booking]:
        return self.uow.bookings.search(status, date_from, date_to, text)

    # ------------------------------------------------------------ commands
    def create(self, request: BookingRequest, user: User) -> Booking:
        booking = self._prepare(request, user).build()
        self.uow.bookings.add(booking)
        self.publisher.publish(
            BookingCreated(
                booking_id=booking.id,
                user_id=user.id,
                actor_id=user.id,
                room_number=booking.room.number,
                total_price=booking.total_price,
                bonus_used=booking.bonus_used,
            )
        )
        self.uow.commit()
        return booking

    def _change_status(self, booking: Booking, action: str, actor: User) -> Booking:
        old, new = BookingStateMachine(booking).apply(action)
        self.uow.flush()
        self.publisher.publish(
            BookingStatusChanged(
                booking_id=booking.id,
                user_id=booking.user_id,
                actor_id=actor.id,
                old_status=old,
                new_status=new,
                bonus_used=booking.bonus_used,
                bonus_earned=booking.bonus_earned,
            )
        )
        self.uow.commit()
        return booking

    def cancel(self, booking_id: int, actor: User) -> Booking:
        booking = self._owned_booking(booking_id, actor)
        machine = BookingStateMachine(booking)
        if not actor.is_admin:
            policy = self._policy()
            if not machine.state.client_can_cancel:
                machine.state.next_status(BookingAction.CANCEL)  # raises a descriptive error if illegal
                raise TransitionNotAllowed("Клієнт може скасувати лише бронювання до заселення")
            if not machine.client_cancel_allowed(self.clock.now(), self.check_in_hour, policy.free_cancellation_hours):
                raise TransitionNotAllowed(
                    f"Безкоштовне скасування можливе не пізніше ніж за {policy.free_cancellation_hours} год до заїзду"
                )
        return self._change_status(booking, BookingAction.CANCEL, actor)

    def admin_action(self, booking_id: int, action: str, admin: User) -> Booking:
        if action not in BookingAction.TRANSITIONS:
            raise ValidationFailed("Невідома дія")
        return self._change_status(self._booking(booking_id), action, admin)

    def _extension_quote(self, booking: Booking, new_check_out: date) -> PriceQuote:
        BookingStateMachine(booking).ensure_can_extend()
        ctx = BookingValidationContext(
            room_id=booking.room_id,
            room_capacity=booking.room.capacity,
            room_is_active=True,
            check_in=booking.check_in,
            check_out=new_check_out,
            guests=booking.guests,
            today=self.clock.today(),
            exclude_booking_id=booking.id,
            previous_check_out=booking.check_out,
        )
        self._extend_chain(self.uow.bookings).validate(ctx)
        builder = (
            BookingBuilder(self._policy())
            .for_user(booking.user)
            .for_room(booking.room)
            .stay(booking.check_in, new_check_out, booking.guests)
        )
        for line in booking.services:
            builder.add_service_item(
                ServiceItem(line.service_id, line.name, line.unit_price, line.pricing_type, line.quantity)
            )
        # Bonus points already paid stay applied to the longer stay.
        return builder.pay_with_bonus(booking.bonus_used, booking.bonus_used).quote()

    def extend_quote(self, booking_id: int, new_check_out: date, actor: User) -> PriceQuote:
        return self._extension_quote(self._owned_booking(booking_id, actor), new_check_out)

    def extend(self, booking_id: int, new_check_out: date, actor: User) -> Booking:
        booking = self._owned_booking(booking_id, actor)
        quote = self._extension_quote(booking, new_check_out)
        old_check_out, old_total, old_bonus = booking.check_out, booking.total_price, booking.bonus_used
        booking.check_out = new_check_out
        apply_quote(booking, quote)
        self.uow.flush()
        self.publisher.publish(
            BookingExtended(
                booking_id=booking.id,
                user_id=booking.user_id,
                actor_id=actor.id,
                old_check_out=old_check_out,
                new_check_out=new_check_out,
                old_total=old_total,
                new_total=booking.total_price,
                bonus_delta=booking.bonus_used - old_bonus,
            )
        )
        self.uow.commit()
        return booking

    # ------------------------------------------------------------ presentation
    def present(self, booking: Booking, *, admin_view: bool) -> BookingOut:
        policy = self._policy()
        actions = BookingStateMachine(booking).allowed_actions(
            for_admin=admin_view,
            now=self.clock.now(),
            check_in_hour=self.check_in_hour,
            free_cancellation_hours=policy.free_cancellation_hours,
        )
        room = booking.room
        return BookingOut(
            id=booking.id,
            room=RoomShort(
                id=room.id,
                number=room.number,
                title=room.title,
                category_name=room.category.name,
                photo_url=room.main_photo_url,
            ),
            user=UserShort.model_validate(booking.user),
            check_in=booking.check_in,
            check_out=booking.check_out,
            guests=booking.guests,
            status=booking.status,
            nights=booking.nights,
            room_cost=booking.room_cost,
            services_cost=booking.services_cost,
            discount=booking.discount,
            bonus_used=booking.bonus_used,
            total_price=booking.total_price,
            bonus_earned=booking.bonus_earned,
            services=[
                BookingServiceOut(
                    service_id=s.service_id, name=s.name, quantity=s.quantity, unit_price=s.unit_price, total=s.total
                )
                for s in booking.services
            ],
            created_at=booking.created_at,
            allowed_actions=actions,
        )
