from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query

from app.bookings.schemas import (
    Acceptance,
    Arrangement,
    BookingFilter,
    BookingView,
    Cancellation,
    Event,
    EventFilter,
    Progress,
    Schedule,
)
from app.bookings.service import Bookings
from app.loads.router import Carrier, Customer, User
from app.loads.service import Loads
from app.onboarding.router import Retry, Service
from app.onboarding.schemas import Page

router = APIRouter(tags=["Bookings and direct arrangements"])


def party(
    svc: Service,
    user: User,
    carrier_id: Annotated[UUID | None, Header(alias="X-Carrier-Id")] = None,
):
    return Bookings(Loads(svc, user, carrier_id))


Party = Annotated[Bookings, Depends(party)]


@router.post("/offers/{offer_id}/accept", status_code=201)
def accept_offer(
    offer_id: UUID, body: Acceptance, customer: Customer, retry: Retry
) -> BookingView:
    return Bookings(customer).command("accept", offer_id, retry, body)


@router.get("/bookings")
def list_bookings(
    service: Party, params: Annotated[BookingFilter, Query()]
) -> Page[BookingView]:
    return service.page(params)


@router.get("/bookings/{booking_id}")
def booking_detail(booking_id: UUID, service: Party) -> BookingView:
    return service.detail(booking_id)


@router.get("/bookings/{booking_id}/events")
def history(
    booking_id: UUID, service: Party, params: Annotated[EventFilter, Query()]
) -> Page[Event]:
    return service.page(params, booking_id)


@router.post("/bookings/{booking_id}/arrangements", status_code=201)
def arrangement(
    booking_id: UUID, service: Party, retry: Retry, body: Arrangement
) -> Event:
    return service.command("arrangement", booking_id, retry, body)


@router.post("/bookings/{booking_id}/cancellation")
def cancellation(
    booking_id: UUID, service: Party, retry: Retry, body: Cancellation
) -> BookingView:
    return service.command("cancellation", booking_id, retry, body)


@router.post("/bookings/{booking_id}/personal-service")
def schedule_service(
    booking_id: UUID, carrier: Carrier, retry: Retry, body: Schedule
) -> BookingView:
    return Bookings(carrier).command("schedule", booking_id, retry, body)


@router.post("/bookings/{booking_id}/progress")
def update_progress(
    booking_id: UUID, carrier: Carrier, retry: Retry, body: Progress
) -> BookingView:
    return Bookings(carrier).command("progress", booking_id, retry, body)
