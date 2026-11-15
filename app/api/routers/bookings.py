from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.core.deps import get_booking_facade, get_current_user, get_optional_user
from app.models import User
from app.schemas.booking import BookingOut, BookingRequest, ExtendRequest, PriceQuoteOut
from app.services.booking_facade import BookingFacade

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


@router.post("/quote", response_model=PriceQuoteOut)
def quote(
    body: BookingRequest,
    user: User | None = Depends(get_optional_user),
    facade: BookingFacade = Depends(get_booking_facade),
):
    return facade.quote(body, user).as_dict()


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(
    body: BookingRequest,
    user: User = Depends(get_current_user),
    facade: BookingFacade = Depends(get_booking_facade),
):
    return facade.present(facade.create(body, user), admin_view=False)


@router.get("/my", response_model=list[BookingOut])
def my_bookings(user: User = Depends(get_current_user), facade: BookingFacade = Depends(get_booking_facade)):
    return [facade.present(b, admin_view=False) for b in facade.list_for_user(user)]


@router.get("/{booking_id}", response_model=BookingOut)
def get_booking(
    booking_id: int, user: User = Depends(get_current_user), facade: BookingFacade = Depends(get_booking_facade)
):
    booking = facade.get(booking_id, user)
    return facade.present(booking, admin_view=user.is_admin and booking.user_id != user.id)


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(
    booking_id: int, user: User = Depends(get_current_user), facade: BookingFacade = Depends(get_booking_facade)
):
    booking = facade.cancel(booking_id, user)
    return facade.present(booking, admin_view=user.is_admin and booking.user_id != user.id)


@router.post("/{booking_id}/extend/quote", response_model=PriceQuoteOut)
def extend_quote(
    booking_id: int,
    body: ExtendRequest,
    user: User = Depends(get_current_user),
    facade: BookingFacade = Depends(get_booking_facade),
):
    return facade.extend_quote(booking_id, body.new_check_out, user).as_dict()


@router.post("/{booking_id}/extend", response_model=BookingOut)
def extend_booking(
    booking_id: int,
    body: ExtendRequest,
    user: User = Depends(get_current_user),
    facade: BookingFacade = Depends(get_booking_facade),
):
    booking = facade.extend(booking_id, body.new_check_out, user)
    return facade.present(booking, admin_view=user.is_admin and booking.user_id != user.id)
