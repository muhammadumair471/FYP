"""Read-only profit projections using the existing owner-only revenue grant."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text

from app.ai.optimization.engine import Job, Proposal, Report, optimize
from app.onboarding.router import Retry, Service
from app.trips.service import Dispatch

router = APIRouter(tags=["Fleet profit optimization"])


@router.post("/companies/{company_id}/ai/optimize")
def profit_plan(
    company_id: UUID,
    body: Proposal,
    svc: Service,
    request: Request,
    response: Response,
    retry: Retry,
) -> Report:
    """Owner-only estimate over submitted alternatives. No assignments or expenses written."""
    response.headers["Cache-Control"] = "private, no-store"
    dispatch = Dispatch(svc, company_id)
    if not dispatch.owner:
        raise HTTPException(403)
    ids = {c.trip_id for c in body.candidates}
    rows = svc.db.execute(
        text("""
        SELECT t.id,t.company_id,coalesce(t.internal_job_id,t.booking_id) AS source_id,
               r.revenue_pkr,dispatch_auth.match_snapshot(t.id) AS plan
        FROM dispatch.trips t JOIN dispatch_auth.trip_revenues() r ON r.trip_id=t.id
        WHERE t.company_id=:cid AND t.id=ANY(CAST(:ids AS uuid[]))
    """),
        {"cid": company_id, "ids": list(ids)},
    ).mappings()
    jobs = {row["id"]: Job.model_validate(row) for row in rows}
    if jobs.keys() != ids:
        raise HTTPException(404)
    return optimize(company_id, body, jobs, request.app.state.settings.matching_routes)
