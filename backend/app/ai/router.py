from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from app.ai.matching.engine import Result, Snapshot, match
from app.onboarding.router import Retry, Service
from app.trips.service import Dispatch

router = APIRouter(tags=["Smart load matching"])


class MatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trip_id: UUID


@router.post("/companies/{company_id}/ai/matching")
def match_trip(
    company_id: UUID,
    body: MatchRequest,
    svc: Service,
    request: Request,
    response: Response,
    retry: Retry,
) -> Result:
    """Read-only heuristic. Always recompute availability, even on retries."""
    response.headers["Cache-Control"] = "private, no-store"
    dispatch = Dispatch(svc, company_id)
    if dispatch.one("trip", body.trip_id).status != "planned":
        raise HTTPException(409)
    data = svc.db.scalar(
        text("SELECT dispatch_auth.match_snapshot(:tid)"), {"tid": body.trip_id}
    )
    if data is None:
        raise HTTPException(409)
    return match(
        Snapshot.model_validate(data), request.app.state.settings.matching_routes
    )
