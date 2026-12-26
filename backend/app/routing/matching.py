"""Fill missing directed lanes only from active city coordinates."""

from math import ceil
from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.matching.engine import Lane, Snapshot
from app.routing.router import catalog
from app.routing.service import RouteService


def resolve_lanes(
    db: Session,
    plan: Snapshot,
    manual: list[Lane],
    routing: RouteService,
    company_id: UUID,
):
    if not plan.pickup or not plan.destination or not plan.drivers:
        return manual, []
    configured = {(lane.origin, lane.destination) for lane in manual}
    origins = sorted(
        {
            t.city
            for t in plan.trucks
            if t.city != plan.pickup
            and t.category == plan.category
            and t.capacity
            and plan.weight
            and t.capacity >= plan.weight
        }
    )
    pairs = [
        (plan.pickup, plan.destination),
        *((origin, plan.pickup) for origin in origins),
    ]
    missing = [pair for pair in pairs if pair not in configured]
    points = catalog(db, {uid for pair in missing for uid in pair})
    lanes = list(manual)
    issues = set()
    for index, (a, b) in enumerate(missing):
        if index >= 4:
            issues.add("Routing budget reached; remaining unverified routes excluded.")
            break
        if not points.get(a) or not points.get(b):
            issues.add("Missing catalog coordinates for a required route.")
            continue
        estimate = routing.estimate(points[a], points[b], scope=f"company/{company_id}")
        if estimate.status != "available":
            issues.add("OSRM unavailable: " + (estimate.reason or "unknown") + ".")
            continue
        if (
            not estimate.distance_m
            or not estimate.duration_s
            or estimate.duration_s > 525600 * 60
        ):
            issues.add("No usable positive OSRM journey for this lane.")
            continue
        lanes.append(
            Lane(
                origin=a,
                destination=b,
                minutes=ceil(estimate.duration_s / 60),
                km=estimate.distance_m / 1000,
                source="osrm",
                estimated_at=estimate.timestamp,
            )
        )
    return lanes, sorted(issues)
