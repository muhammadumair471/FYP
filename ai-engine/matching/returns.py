"""City-level backhauls. Each suggestion is an independent alternative."""

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Rate = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Limit = Annotated[float, Field(strict=True, ge=0, le=5000, allow_inf_nan=False)]


class ReturnSearch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trip_id: UUID
    return_by: AwareDatetime
    remaining_capacity_kg: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    pickup_radius_km: Limit
    max_detour_km: Limit
    handling_minutes: int = Field(strict=True, ge=0, le=1440)
    revenue_per_loaded_km_pkr: Rate | None = None
    cost_per_total_km_pkr: Rate | None = None


class Freight(BaseModel):
    id: UUID
    pickup_id: UUID
    destination_id: UUID
    pickup_start: AwareDatetime
    pickup_end: AwareDatetime
    weight: Decimal


class ReturnPlan(BaseModel):
    origin: UUID | None
    home: UUID | None
    ready: AwareDatetime
    cutoff: AwareDatetime
    capacity: Decimal
    loads: list[Freight]


class Leg(BaseModel):
    km: float = Field(ge=0, allow_inf_nan=False)
    seconds: int = Field(ge=0)
    source: Literal["manual", "osrm", "same_city"]


class Suggestion(BaseModel):
    rank: int = 0
    load_id: UUID
    pickup_id: UUID
    destination_id: UUID
    weight_kg: Decimal
    pickup_at: AwareDatetime
    home_at: AwareDatetime
    direct_km: float
    approach_km: float
    loaded_km: float
    onward_km: float
    detour_km: float
    route_fit: float
    estimated_revenue_pkr: Decimal | None
    estimated_profit_pkr: Decimal | None
    sources: list[str]
    explanation: str


class ReturnReport(BaseModel):
    approval_required: Literal[True] = True
    suggestions: list[Suggestion] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def money(km, rate):
    return (
        (Decimal(str(km)) * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if rate is not None
        else None
    )


def rank(plan: ReturnPlan, search: ReturnSearch, route) -> ReturnReport:
    report = ReturnReport()
    if not plan.loads:
        return report
    if not plan.origin or not plan.home or plan.origin == plan.home:
        report.warnings.append("Distinct active trip cities required.")
        return report
    direct = route(plan.origin, plan.home)
    if not direct or not direct.km:
        report.warnings.append("Direct return route unavailable.")
        return report
    if len(plan.loads) > 100:
        report.warnings.append(
            "Screened the first 100 loads, prioritizing reverse routes."
        )
    if search.revenue_per_loaded_km_pkr is None or search.cost_per_total_km_pkr is None:
        report.warnings.append("Missing rates leave financial estimates incomplete.")
    missing = False
    for load in plan.loads[:100]:
        if (
            load.weight > min(plan.capacity, search.remaining_capacity_kg)
            or load.pickup_end <= plan.ready
        ):
            continue
        approach = route(plan.origin, load.pickup_id)
        if not approach:
            missing = True
            continue
        pickup = max(
            load.pickup_start, plan.ready + timedelta(seconds=approach.seconds)
        )
        if approach.km > search.pickup_radius_km or pickup >= load.pickup_end:
            continue
        onward = route(load.destination_id, plan.home)
        if not onward:
            missing = True
            continue
        pickup_home = route(load.pickup_id, plan.home)
        if not pickup_home:
            missing = True
            continue
        if onward.km >= min(direct.km, pickup_home.km):
            continue
        loaded = route(load.pickup_id, load.destination_id)
        if not loaded or not loaded.km:
            missing = True
            continue
        total = round(approach.km + loaded.km + onward.km, 6)
        detour = max(0, round(total - direct.km, 6))
        home_at = pickup + timedelta(
            seconds=loaded.seconds + onward.seconds, minutes=search.handling_minutes
        )
        if detour > search.max_detour_km or home_at > min(
            plan.cutoff, search.return_by
        ):
            continue
        fit = round((direct.km - onward.km) / (direct.km + detour), 6)
        revenue = money(loaded.km, search.revenue_per_loaded_km_pkr)
        cost = money(total, search.cost_per_total_km_pkr)
        profit = revenue - cost if revenue is not None and cost is not None else None
        label = "Exact reverse" if not approach.km and not onward.km else "Toward home"
        report.suggestions.append(
            Suggestion(
                load_id=load.id,
                pickup_id=load.pickup_id,
                destination_id=load.destination_id,
                weight_kg=load.weight,
                pickup_at=pickup,
                home_at=home_at,
                direct_km=direct.km,
                approach_km=approach.km,
                loaded_km=loaded.km,
                onward_km=onward.km,
                detour_km=detour,
                route_fit=fit,
                estimated_revenue_pkr=revenue,
                estimated_profit_pkr=profit,
                sources=sorted({x.source for x in (direct, approach, loaded, onward)}),
                explanation=f"{label}. {approach.km:g} km to pickup, {detour:g} km extra, {fit:.1%} route fit. Revenue basis {loaded.km:g} loaded km. Cost basis {total:g} total km. Estimates require supplied rates.",
            )
        )
    if missing:
        report.warnings.append(
            "Unverified routes omitted. Check lane coverage or retry after provider limits reset."
        )
    report.suggestions.sort(
        key=lambda s: (
            -s.route_fit,
            s.approach_km,
            -(s.estimated_profit_pkr or 0),
            s.home_at,
            s.load_id,
        )
    )
    for i, item in enumerate(report.suggestions, 1):
        item.rank = i
    return report
