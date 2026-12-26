from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

from app.auth.schemas import Profile
from app.onboarding.schemas import (
    Activation,
    Companies,
    CompanyCreate,
    CompanyPatch,
    CompanyView,
    EditProfile,
    Flags,
    Invitation,
    Invite,
    Member,
    Page,
    Paging,
    Roster,
)
from app.onboarding.service import Onboarding, service

router = APIRouter(tags=["Profiles and companies"])
Service = Annotated[Onboarding, Depends(service, scope="function")]
Retry = Annotated[UUID, Header(alias="Idempotency-Key")]


@router.patch("/users/me")
def edit_profile(body: EditProfile, svc: Service, retry: Retry) -> Profile:
    return svc.command("profile", retry, body)


@router.post("/users/me/roles")
def activate_role(body: Activation, svc: Service, retry: Retry) -> Profile:
    return svc.command("role", retry, body)


@router.get("/users/me/invitations")
def pending_invitations(
    params: Annotated[Paging, Query()], svc: Service
) -> Page[Invitation]:
    return svc.page(params, "invitations")


@router.get("/companies")
def my_companies(
    params: Annotated[Companies, Query()], svc: Service
) -> Page[CompanyView]:
    return svc.page(params, "companies")


@router.post("/companies", status_code=201)
def create_company(body: CompanyCreate, svc: Service, retry: Retry) -> CompanyView:
    return svc.command("create", retry, body)


@router.get("/companies/{company_id}")
def company(company_id: UUID, svc: Service) -> CompanyView:
    return svc.company(company_id)


@router.patch("/companies/{company_id}")
def edit_company(
    company_id: UUID, body: CompanyPatch, svc: Service, retry: Retry
) -> CompanyView:
    return svc.command("edit", retry, body, company_id)


@router.get("/companies/{company_id}/members")
def roster(
    company_id: UUID, params: Annotated[Roster, Query()], svc: Service
) -> Page[Member]:
    return svc.page(params, "roster", company_id)


@router.post("/companies/{company_id}/members", status_code=201)
def invite(company_id: UUID, body: Invite, svc: Service, retry: Retry) -> Member:
    return svc.command("invite", retry, body, company_id)


async def empty_body(request: Request):
    if await request.body():
        raise HTTPException(422)


@router.post(
    "/companies/{company_id}/members/{member_id}/accept",
    dependencies=[Depends(empty_body)],
)
def accept(company_id: UUID, member_id: UUID, svc: Service, retry: Retry) -> Member:
    return svc.command("accept", retry, cid=company_id, mid=member_id)


@router.patch("/companies/{company_id}/members/{member_id}")
def replace(
    company_id: UUID, member_id: UUID, body: Flags, svc: Service, retry: Retry
) -> Member:
    return svc.command("replace", retry, body, company_id, member_id)


@router.delete("/companies/{company_id}/members/{member_id}", status_code=204)
def revoke(company_id: UUID, member_id: UUID, svc: Service, retry: Retry):
    svc.command("revoke", retry, cid=company_id, mid=member_id)
