from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from app.ai.matching.engine import Result, Snapshot, match
from app.onboarding.router import Retry, Service
from app.routing.matching import resolve_lanes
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

    def snapshot():
        data = svc.db.scalar(
            text("SELECT dispatch_auth.match_snapshot(:tid)"), {"tid": body.trip_id}
        )
        if data is None:
            raise HTTPException(409)
        return Snapshot.model_validate(data)

    plan = snapshot()
    config = request.app.state.settings
    lanes = config.matching_routes
    issues = []
    if config.osrm_matching_enabled:
        lanes, issues = resolve_lanes(
            svc.db, plan, lanes, request.app.state.routing, company_id
        )
        # Provider I/O may outlast a resource or trip state change.
        refreshed = snapshot()
        if (refreshed.start, refreshed.end) != (plan.start, plan.end):
            raise HTTPException(409)
        plan = refreshed
    result = match(plan, lanes)
    result.exclusions.extend(issues)
    return result
