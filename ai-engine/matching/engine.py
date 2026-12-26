"""Score only resources cleared by the private dispatch snapshot and time checks."""

from datetime import timedelta
from decimal import Decimal
from heapq import nsmallest
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

WEIGHTS = {
    "capacity": 0.30,
    "proximity": 0.25,
    "route": 0.20,
    "category": 0.15,
    "availability": 0.10,
}


class Lane(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    origin: UUID
    destination: UUID
    minutes: int = Field(strict=True, gt=0, le=525600)
    km: float | None = Field(default=None, strict=True, gt=0)

    source: Literal["manual", "osrm"] = "manual"
    estimated_at: AwareDatetime | None = None


class Resource(BaseModel):
    id: UUID
    ready: AwareDatetime


class Truck(Resource):
    capacity: Decimal | None
    category: UUID
    city: UUID


class Snapshot(BaseModel):
    """Only active, authorized, calendar-cleared resources may enter this projection."""

    start: AwareDatetime
    end: AwareDatetime
    checked_at: AwareDatetime
    pickup: UUID | None
    destination: UUID | None
    category: UUID | None
    weight: Decimal | None
    trucks: list[Truck]
    drivers: list[Resource]


class Candidate(BaseModel):
    rank: int
    vehicle_id: UUID
    driver_id: UUID
    utilization: float
    empty_km: float | None
    route_source: Literal["manual", "missing", "same_city", "osrm"]
    score: float = Field(ge=0, le=100)
    features: dict[str, float | None]
    reasons: list[str]


class Result(BaseModel):
    basis: Literal["weighted_v1", "capacity_only"] = "weighted_v1"
    checked_at: AwareDatetime
    candidates: list[Candidate] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    reservation_created: Literal["no"] = "no"


def match(plan: Snapshot, lanes: list[Lane]) -> Result:
    result = Result(checked_at=plan.checked_at)
    routes = {(lane.origin, lane.destination): lane for lane in lanes}
    loaded = routes.get((plan.pickup, plan.destination))
    if not plan.category or not plan.weight or plan.weight <= 0:
        result.exclusions.append("Missing valid category or load weight.")
    if not loaded:
        result.exclusions.append("No trusted pickup-to-destination duration.")
    elif plan.start <= plan.checked_at or plan.end - plan.start < timedelta(
        minutes=loaded.minutes
    ):
        result.exclusions.append("The scheduled window cannot cover this route.")
    if not plan.drivers:
        result.exclusions.append("No active driver is free for the trip.")
    if not plan.trucks:
        result.exclusions.append("No available truck covers the scheduled dates.")
    if result.exclusions:
        return result

    # Select the scoring basis only after eliminating trucks with no feasible driver.
    first_driver = min(d.ready for d in plan.drivers)
    eligible = []
    reasons = set()
    for truck in plan.trucks:
        if truck.category != plan.category:
            reasons.add("Vehicle category mismatch.")
            continue
        if not truck.capacity or truck.capacity < plan.weight:
            reasons.add("Insufficient or unknown registered capacity.")
            continue
        approach = (
            routes.get((truck.city, plan.pickup)) if truck.city != plan.pickup else None
        )
        if truck.city != plan.pickup and not approach:
            reasons.add("Unknown travel time to pickup.")
            continue
        minutes = approach.minutes if approach else 0
        departure = plan.start - timedelta(minutes=minutes)
        if departure < max(plan.checked_at, truck.ready):
            reasons.add("Truck cannot reach pickup in time.")
            continue
        if first_driver > departure:
            reasons.add("No driver available early enough for pickup.")
            continue
        eligible.append((truck, departure, minutes, approach.km if approach else 0.0))

    result.exclusions = sorted(reasons)
    if any(km is None for _, _, _, km in eligible):
        result.basis = "capacity_only"

    def scores():
        for truck, departure, minutes, km in eligible:
            utilization = float(plan.weight / truck.capacity)
            for driver in plan.drivers:
                ready = max(plan.checked_at, truck.ready, driver.ready)
                if ready > departure:
                    continue
                slack = (departure - ready).total_seconds() / 60
                features = {
                    "capacity": utilization,
                    "proximity": None if km is None else 100 / (100 + km),
                    "route": loaded.minutes / (loaded.minutes + minutes),
                    "category": 1.0,
                    "availability": min(1.0, slack / 120),
                }
                if result.basis == "capacity_only":
                    score = utilization
                else:
                    score = sum(features[k] * weight for k, weight in WEIGHTS.items())
                yield (
                    round(100 * score, 6),
                    truck,
                    driver,
                    km,
                    minutes,
                    slack,
                    features,
                )

    best = nsmallest(20, scores(), key=lambda row: (-row[0], row[1].id, row[2].id))
    for rank, (score, truck, driver, km, minutes, slack, features) in enumerate(
        best, 1
    ):
        approach = routes.get((truck.city, plan.pickup)) if minutes else None
        distance = "distance unavailable" if km is None else f"{km:g} km"
        reasons = [
            f"{plan.weight} kg of {truck.capacity} kg registered capacity ({features['capacity']:.1%}).",
            "Exact active vehicle category; driver and truck calendars clear.",
            f"Pickup approach: {minutes} min, {distance}. Loaded leg: {loaded.minutes} min ({loaded.source}).",
            f"{slack:.1f} minutes of scheduling slack before departure.",
        ]
        for leg, lane in (("Pickup", approach), ("Loaded", loaded)):
            if lane and lane.source == "osrm" and lane.estimated_at:
                reasons.append(
                    f"{leg} city-level OSRM estimate at {lane.estimated_at.isoformat()}."
                )
        if result.basis == "capacity_only":
            reasons.append(
                "Capacity-only ranking for all pairs because a pickup distance is missing."
            )
        result.candidates.append(
            Candidate(
                rank=rank,
                vehicle_id=truck.id,
                driver_id=driver.id,
                score=score,
                utilization=features["capacity"],
                empty_km=km,
                features=features,
                route_source="same_city"
                if not minutes
                else "missing"
                if km is None
                else approach.source,
                reasons=reasons,
            )
        )
    return result
