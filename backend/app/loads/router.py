from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response, UploadFile

from app.auth.dependencies import current_user
from app.auth.schemas import Profile
from app.fleet.storage import single_file
from app.loads.schemas import (
    Cancel,
    Cancelled,
    Discovery,
    Draft,
    Edit,
    History,
    Listing,
    Photo,
    Shipment,
)
from app.loads.service import Loads
from app.onboarding.router import Retry, Service
from app.onboarding.schemas import Page, Paging

router = APIRouter(tags=["Customer loads and marketplace"])
User = Annotated[Profile, Depends(current_user)]


def customer(svc: Service, user: User):
    return Loads(svc, user)


def carrier(
    svc: Service, user: User, carrier_id: Annotated[UUID, Header(alias="X-Carrier-Id")]
):
    return Loads(svc, user, carrier_id)


Customer = Annotated[Loads, Depends(customer)]
Carrier = Annotated[Loads, Depends(carrier)]


@router.post("/loads", status_code=201)
def create_load(body: Draft, service: Customer, retry: Retry) -> Shipment:
    return service.command("create", retry, body=body)


@router.get("/users/me/loads")
def my_loads(service: Customer, params: Annotated[History, Query()]) -> Page[Shipment]:
    return service.page(params)


@router.get("/loads/{load_id}")
def own_load(load_id: UUID, service: Customer) -> Shipment:
    return service.shipment(service.owned(load_id))


@router.patch("/loads/{load_id}")
def update_load(load_id: UUID, body: Edit, service: Customer, retry: Retry) -> Shipment:
    return service.command("edit", retry, load_id, body)


@router.post("/loads/{load_id}/publish")
def publish_load(load_id: UUID, service: Customer, retry: Retry) -> Shipment:
    return service.command("publish", retry, load_id)


@router.post("/loads/{load_id}/cancel")
def cancel_load(
    load_id: UUID, body: Cancel, service: Customer, retry: Retry
) -> Cancelled:
    return service.command("cancel", retry, load_id, body)


@router.get("/loads/{load_id}/images")
def load_images(
    load_id: UUID, service: Customer, params: Annotated[Paging, Query()]
) -> Page[Photo]:
    return service.page(params, load_id)


@router.post(
    "/loads/{load_id}/images", status_code=201, dependencies=[Depends(single_file)]
)
def add_load_photo(
    load_id: UUID, service: Customer, retry: Retry, file: UploadFile
) -> Photo:
    return service.command("upload", retry, load_id, file=file)


@router.get("/loads/{load_id}/images/{image_id}", response_class=Response)
def view_load_photo(load_id: UUID, image_id: UUID, service: Customer) -> Response:
    return service.download(load_id, image_id)


@router.delete("/loads/{load_id}/images/{image_id}", status_code=204)
def remove_load_photo(load_id: UUID, image_id: UUID, service: Customer, retry: Retry):
    service.command("discard", retry, load_id, iid=image_id)


@router.get("/loads")
def browse_loads(
    service: Carrier, params: Annotated[Discovery, Query()]
) -> Page[Listing]:
    return service.page(params)


@router.get("/marketplace/loads/{load_id}")
def marketplace_detail(load_id: UUID, service: Carrier) -> Listing:
    return service.listing(load_id)
