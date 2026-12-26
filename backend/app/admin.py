"""Purpose-specific review queues with no general user or document serializer."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text

from app.api.pagination import market_page
from app.auth.dependencies import require_role
from app.auth.security import digest
from app.loads.schemas import Input
from app.onboarding.router import Retry, Service
from app.onboarding.schemas import Page, Paging


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(tags=["Reviews"], dependencies=[Depends(private)])
admin = APIRouter(prefix="/admin", dependencies=[Depends(require_role("admin"))])
Note = Annotated[
    str, Field(min_length=3, max_length=500, pattern=r"^[^\x00-\x1f\x7f]+$")
]
State = Literal["pending", "approved", "rejected"]


class Verification(Input):
    subject_type: Literal["transporter", "company"]
    company_id: UUID | None = None
    statement: Note

    @model_validator(mode="after")
    def subject(self):
        if (self.subject_type == "company") != (self.company_id is not None):
            raise ValueError("Company ID required only for company requests")
        return self


class Complaint(Input):
    load_id: UUID
    statement: Note


class Reason(Input):
    reason: Note


class Decision(Reason):
    decision: Literal["approved", "rejected"]


class Case(BaseModel):
    id: UUID
    subject_type: str
    display_name: str
    statement: str
    status: State
    submitted_at: datetime
    decision_reason: str | None = None
    load_id: UUID | None = None


class Listing(BaseModel):
    id: UUID
    goods_category: str
    weight_kg: Decimal
    pickup_date: date
    created_at: datetime


class Audit(BaseModel):
    id: UUID
    actor_id: UUID
    action: str
    target_type: str
    target_id: UUID
    reason: str
    created_at: datetime


class Filter(Paging):
    status: State | None = None
    subject_type: (
        Literal[
            "company", "transporter", "vehicle", "personal_vehicle", "driver", "load"
        ]
        | None
    ) = None


class History(Paging):
    action: Literal["admin.approved", "admin.rejected", "admin.removed"] | None = None
    actor_id: UUID | None = None
    target_id: UUID | None = None


class Listings(Paging):
    goods_category: str | None = Field(None, min_length=1, max_length=50)
    id: UUID | None = None


ROWS = """SELECT *,created_at AS submitted_at FROM dispatch_auth.review_rows(:bucket,:mine) WHERE true"""


def page(svc, params, sql, model, bucket=None, mine=False):
    values = params.model_dump(exclude={"cursor", "limit"}, exclude_none=True)
    for field in values:
        sql += f" AND {field}=:{field}"
    if bucket:
        values.update(bucket=bucket, mine=mine)
    scope = digest(f"reviews/{svc.actor}/{model.__name__}/{values}")
    return market_page(svc.db, svc.secret, scope, params, sql, values, model)


def one(svc, bucket, target, mine=False):
    row = (
        svc.db.execute(
            text(ROWS + " AND id=:id"), {"bucket": bucket, "mine": mine, "id": target}
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404)
    return Case.model_validate(row)


def submit(svc, retry, body, kind, target):
    bucket = "reports" if kind == "load" else "verifications"
    args = {
        "op": "submit/" + bucket,
        "retry": retry,
        "hash": digest(body.model_dump_json()),
    }
    prior = svc.db.scalar(
        text("SELECT dispatch_auth.previous_result(:op,:retry,:hash)"), args
    )
    if prior:
        return one(svc, bucket, UUID(prior["id"]), True)
    case = svc.db.scalar(
        text(
            "SELECT dispatch_auth.submit_case(:kind,CAST(:target AS uuid),:statement)"
        ),
        {"kind": kind, "target": target, "statement": body.statement},
    )
    svc.db.execute(
        text(
            """SELECT dispatch_auth.record_result(:op,:retry,:hash,NULL,:case,:bucket,jsonb_build_object('id',CAST(:case AS uuid)))"""
        ),
        {**args, "case": case, "bucket": bucket},
    )
    return one(svc, bucket, case, True)


@router.post("/verifications", status_code=201, response_model_exclude_none=True)
def request_review(body: Verification, svc: Service, retry: Retry) -> Case:
    return submit(svc, retry, body, body.subject_type, body.company_id)


@router.post("/reports", status_code=201, response_model_exclude_none=True)
def report(body: Complaint, svc: Service, retry: Retry) -> Case:
    return submit(svc, retry, body, "load", body.load_id)


def decide(svc, bucket, target, body, retry):
    svc.db.execute(
        text(
            "SELECT dispatch_auth.admin_decide(:bucket,:target,:outcome,:reason,:retry,:fingerprint)"
        ),
        {
            "bucket": bucket,
            "target": target,
            "outcome": getattr(body, "decision", "removed"),
            "reason": body.reason,
            "retry": retry,
            "fingerprint": digest(body.model_dump_json()),
        },
    )


def register_queue(bucket):
    prefix = "/" + bucket
    if bucket != "documents":

        @router.get(prefix, name="my_" + bucket, response_model_exclude_none=True)
        def mine(svc: Service, params: Annotated[Filter, Query()]) -> Page[Case]:
            return page(svc, params, ROWS, Case, bucket, True)

    @admin.get(prefix, name="admin_" + bucket, response_model_exclude_none=True)
    def cases(svc: Service, params: Annotated[Filter, Query()]) -> Page[Case]:
        return page(svc, params, ROWS, Case, bucket)

    @admin.get(
        prefix + "/{case_id}",
        name="inspect_" + bucket,
        response_model_exclude_none=True,
    )
    def detail(case_id: UUID, svc: Service) -> Case:
        return one(svc, bucket, case_id)

    @admin.post(
        prefix + "/{case_id}/decision",
        name="decide_" + bucket,
        response_model_exclude_none=True,
    )
    def review(case_id: UUID, body: Decision, svc: Service, retry: Retry) -> Case:
        decide(svc, bucket, case_id, body, retry)
        return one(svc, bucket, case_id)


for queue in ("verifications", "documents", "reports"):
    register_queue(queue)


@admin.get("/loads")
def listings(svc: Service, params: Annotated[Listings, Query()]) -> Page[Listing]:
    return page(
        svc, params, "SELECT * FROM dispatch_auth.open_listings() WHERE true", Listing
    )


@admin.post("/loads/{load_id}/moderation")
def moderate(load_id: UUID, body: Reason, svc: Service, retry: Retry):
    decide(svc, "loads", load_id, body, retry)
    return {"load_id": load_id, "status": "cancelled"}


@admin.get("/audit-logs")
def audit(svc: Service, params: Annotated[History, Query()]) -> Page[Audit]:
    return page(
        svc, params, "SELECT * FROM dispatch_auth.admin_history() WHERE true", Audit
    )


router.include_router(admin)
