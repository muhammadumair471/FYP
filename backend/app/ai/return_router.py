from datetime import UTC, datetime, timedelta
from functools import cache
from math import ceil
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text

from app.ai.matching.returns import Leg, ReturnPlan, ReturnReport, ReturnSearch, rank
from app.onboarding.router import Retry, Service
from app.routing.router import catalog
from app.trips.service import Dispatch

router = APIRouter(tags=["Empty return matching"])


@router.post("/companies/{company_id}/ai/return-loads")
def returns(
    company_id: UUID,
    body: ReturnSearch,
    request: Request,
    response: Response,
    svc: Service,
    retry: Retry,
) -> ReturnReport:
    """Read-only alternatives for dispatcher review. Never submits offers or reserves capacity."""
    response.headers["Cache-Control"] = "private, no-store"
    dispatch = Dispatch(svc, company_id)
    dispatch.one("trip", body.trip_id)
    if not svc.db.scalar(
        text("""SELECT EXISTS(SELECT FROM dispatch_auth.memberships(dispatch.actor()) m
        WHERE m.company_id=:cid AND dispatch_auth.can_represent(m.carrier_id))"""),
        {"cid": company_id},
    ):
        raise HTTPException(403)
    now = datetime.now(UTC)
    if not now < body.return_by <= now + timedelta(days=90):
        raise HTTPException(422)

    def snapshot():
        data = svc.db.scalar(
            text("SELECT dispatch_auth.return_snapshot(:tid,:deadline,:kg)"),
            {
                "tid": body.trip_id,
                "deadline": body.return_by,
                "kg": body.remaining_capacity_kg,
            },
        )
        if not data:
            raise HTTPException(409)
        return ReturnPlan.model_validate(data)

    plan = snapshot()
    if body.remaining_capacity_kg > plan.capacity or body.return_by <= plan.ready:
        raise HTTPException(422)
    if not plan.origin or not plan.home:
        return ReturnReport(warnings=["Trip city information unavailable."])
    ids = {plan.origin, plan.home}
    for freight in plan.loads:
        ids.update((freight.pickup_id, freight.destination_id))
    points = catalog(svc.db, ids)
    lanes = {
        (r.origin, r.destination): r for r in request.app.state.settings.matching_routes
    }
    budget = 6

    @cache
    def route(a, b):
        nonlocal budget
        if a not in points or b not in points:
            return None
        if a == b:
            return Leg(km=0, seconds=0, source="same_city")
        lane = lanes.get((a, b))
        if lane and lane.km:
            return Leg(km=lane.km, seconds=60 * lane.minutes, source="manual")
        if budget and points[a] and points[b]:
            budget -= 1
            r = request.app.state.routing.estimate(
                points[a], points[b], scope=f"company/{company_id}"
            )
            if (
                r.status == "available"
                and r.distance_m
                and r.duration_s
                and r.duration_s <= 90 * 86400
            ):
                return Leg(
                    km=r.distance_m / 1000, seconds=ceil(r.duration_s), source="osrm"
                )
        return None

    result = rank(plan, body, route)
    if result.suggestions:
        fresh = snapshot()
        if (fresh.home, fresh.origin, fresh.capacity) != (
            plan.home,
            plan.origin,
            plan.capacity,
        ):
            raise HTTPException(409)
        budget = 0
        result = rank(fresh, body, route)
    return result
