"""Recipient identity is always supplied by the authenticated database session."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import text

from app.api.pagination import market_page
from app.auth.security import digest
from app.onboarding.router import Retry, Service
from app.onboarding.schemas import Page, Paging


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(
    prefix="/notifications", tags=["Notifications"], dependencies=[Depends(private)]
)
READ = "SELECT id,event_type,message,created_at,read_at FROM dispatch_auth.my_notices(CAST(:cid AS uuid)) WHERE true"


class Notice(BaseModel):
    id: UUID
    event_type: str
    message: str
    created_at: datetime
    read_at: datetime | None


class Inbox(Paging):
    company_id: UUID | None = None
    unread: bool = False


class Count(BaseModel):
    unread_count: int


@router.get("")
def inbox(svc: Service, params: Annotated[Inbox, Query()]) -> Page[Notice]:
    if params.company_id:
        svc.company(params.company_id)
    scope = digest(f"inbox/{svc.actor}/{params.company_id}/{params.unread}")
    return market_page(
        svc.db,
        svc.secret,
        scope,
        params,
        READ + (" AND read_at IS NULL" if params.unread else ""),
        {"cid": params.company_id},
        Notice,
    )


@router.get("/unread-count")
def count(svc: Service, company_id: UUID | None = None) -> Count:
    if company_id:
        svc.company(company_id)
    n = svc.db.scalar(
        text(
            "SELECT count(*) FROM dispatch_auth.my_notices(CAST(:cid AS uuid)) WHERE read_at IS NULL"
        ),
        {"cid": company_id},
    )
    return Count(unread_count=n)


@router.post("/{notification_id}/read")
def read(notification_id: UUID, svc: Service, retry: Retry) -> Notice:
    cid = svc.db.scalar(
        text("SELECT dispatch_auth.read_notice(:id)"), {"id": notification_id}
    )
    row = (
        svc.db.execute(text(READ + " AND id=:id"), {"cid": cid, "id": notification_id})
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404)
    return Notice.model_validate(row)
