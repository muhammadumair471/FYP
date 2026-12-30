from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query

from app.loads.router import Carrier, Customer, User
from app.loads.service import Loads
from app.offers.schemas import Comparison, Mine, OfferView, Quote, Revision, Withdrawn
from app.offers.service import Offers
from app.onboarding.router import Retry, Service, empty_body
from app.onboarding.schemas import Page

router = APIRouter(tags=["Transporter offers"])


@router.get("/loads/{load_id}/offers")
def compare_quotes(
    load_id: UUID, customer: Customer, params: Annotated[Comparison, Query()]
) -> Page[OfferView]:
    return Offers(customer).page(params, load_id)


@router.get("/offers")
def carrier_quotes(
    carrier: Carrier, params: Annotated[Mine, Query()]
) -> Page[OfferView]:
    return Offers(carrier).page(params)


@router.post("/loads/{load_id}/offers", status_code=201)
def submit_quote(
    load_id: UUID, body: Quote, carrier: Carrier, retry: Retry
) -> OfferView:
    carrier.require_market_load(load_id)
    return Offers(carrier).write("submit", retry, load_id, body)


@router.get("/offers/{offer_id}")
def quote_detail(
    offer_id: UUID,
    svc: Service,
    user: User,
    carrier_id: Annotated[UUID | None, Header(alias="X-Carrier-Id")] = None,
) -> OfferView:
    return Offers(Loads(svc, user, carrier_id)).detail(offer_id)


@router.post("/offers/{offer_id}/revisions", status_code=201)
def revise_quote(
    offer_id: UUID, body: Revision, carrier: Carrier, retry: Retry
) -> OfferView:
    return Offers(carrier).write("revise", retry, offer_id, body)


@router.post("/offers/{offer_id}/withdraw", dependencies=[Depends(empty_body)])
def withdraw_quote(offer_id: UUID, carrier: Carrier, retry: Retry) -> Withdrawn:
    return Offers(carrier).write("withdraw", retry, offer_id)
