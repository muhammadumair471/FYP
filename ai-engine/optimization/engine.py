"""Fixed-window assignment selection using integer paisa and a shared conflict graph."""

from datetime import datetime, timedelta
from decimal import Decimal
from itertools import combinations
from typing import Annotated, Literal
from uuid import UUID

from app.ai.matching.engine import Lane, Snapshot
from ortools.sat.python import cp_model
from pydantic import BaseModel, ConfigDict, Field, model_validator

Money = Annotated[
    Decimal, Field(ge=0, max_digits=16, decimal_places=2, allow_inf_nan=False)
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Costs(Strict):
    fuel: Money | None = None
    driver: Money | None = None
    tolls: Money | None = None
    maintenance: Money | None = None
    other: Money | None = None


class Option(Strict):
    trip_id: UUID
    vehicle_id: UUID
    driver_id: UUID
    costs_pkr: Costs = Field(default_factory=Costs)


class Proposal(Strict):
    candidates: list[Option] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique(self):
        keys = {(c.trip_id, c.vehicle_id, c.driver_id) for c in self.candidates}
        if len(keys) != len(self.candidates):
            raise ValueError("Duplicate trip, truck and driver")
        if len({c.trip_id for c in self.candidates}) > 25:
            raise ValueError("At most 25 distinct trips")
        return self


class Job(BaseModel):
    company_id: UUID
    source_id: UUID
    revenue_pkr: Money | None
    plan: Snapshot | None


class Choice(Option):
    candidate_index: int
    revenue_pkr: Decimal
    estimated_cost_pkr: Decimal
    expected_profit_pkr: Decimal
    busy_from: datetime
    busy_until: datetime
    explanation: str


class Rejection(BaseModel):
    candidate_index: int
    reasons: list[str]
    incomplete: bool = False


class Report(BaseModel):
    status: Literal["complete", "incomplete"]
    solver_status: str
    selection_method: str
    selected: list[Choice]
    rejected: list[Rejection]
    expected_profit_pkr: Decimal | None
    baseline_profit_pkr: Decimal | None
    baseline_indices: list[int]
    improvement_pkr: Decimal | None
    assumptions: list[str]
    explanation: str


def evaluate(i, c, job, cid, minutes):
    if job is None or job.company_id != cid or job.plan is None:
        return Rejection(candidate_index=i, reasons=["trip_ineligible_or_unavailable"])
    p = job.plan
    truck = next((t for t in p.trucks if t.id == c.vehicle_id), None)
    driver = next((d for d in p.drivers if d.id == c.driver_id), None)
    failed = []
    missing = [
        "missing_" + name
        for name, value in c.costs_pkr.model_dump().items()
        if value is None
    ]
    if job.revenue_pkr is None:
        missing.append("missing_revenue")
    if not p.category:
        missing.append("missing_category")
    if not p.weight or p.weight <= 0:
        missing.append("missing_weight")
    if not truck:
        failed.append("truck_unavailable_or_out_of_scope")
    elif not truck.capacity or truck.capacity <= 0:
        missing.append("missing_capacity")
    elif p.weight and truck.capacity < p.weight:
        failed.append("over_capacity")
    if truck and p.category and truck.category != p.category:
        failed.append("wrong_category")
    if not driver:
        failed.append("driver_unavailable_or_out_of_scope")
    loaded = minutes.get((p.pickup, p.destination))
    if not loaded:
        missing.append("missing_loaded_duration")
    elif p.start + timedelta(minutes=loaded) > p.end:
        failed.append("insufficient_trip_window")
    if truck:
        approach = 0 if truck.city == p.pickup else minutes.get((truck.city, p.pickup))
        if approach is None:
            missing.append("missing_approach_duration")
        else:
            departure = p.start - timedelta(minutes=approach)
            if p.start <= p.checked_at or departure < max(p.checked_at, truck.ready):
                failed.append("truck_not_ready")
            if driver and driver.ready > departure:
                failed.append("driver_not_ready")
    if missing or failed:
        return Rejection(
            candidate_index=i, reasons=failed + missing, incomplete=bool(missing)
        )
    cost = sum(c.costs_pkr.model_dump().values(), Decimal("0.00"))
    net = job.revenue_pkr - cost
    if net <= 0:
        return Rejection(candidate_index=i, reasons=["nonpositive_profit"])
    return Choice(
        **c.model_dump(),
        candidate_index=i,
        revenue_pkr=job.revenue_pkr,
        estimated_cost_pkr=cost,
        expected_profit_pkr=net,
        busy_from=departure,
        busy_until=p.end,
        explanation=f"PKR {job.revenue_pkr:.2f} less {cost:.2f} estimated. {approach} approach and {loaded} loaded minutes.",
    )


def conflict(a, b, jobs, minutes):
    if jobs[a.trip_id].source_id == jobs[b.trip_id].source_id:
        return ["same_load"]
    shared = []
    if a.vehicle_id == b.vehicle_id:
        shared.append("truck_overlap")
    if a.driver_id == b.driver_id:
        shared.append("driver_overlap")
    if not shared:
        return []
    if a.busy_from > b.busy_from:
        a, b = b, a
    if a.busy_until > b.busy_from:
        return shared
    # Only use verified free time inside the earlier slot for repositioning.
    first = jobs[a.trip_id].plan
    second = jobs[b.trip_id].plan
    staging = next(t.city for t in second.trucks if t.id == b.vehicle_id)
    if first.destination == staging:
        return []
    back = minutes.get((first.destination, staging))
    if not back:
        return ["missing_reposition_duration"]
    total = minutes[first.pickup, first.destination] + back
    return (
        ["insufficient_reposition_time"]
        if first.start + timedelta(minutes=total) > first.end
        else []
    )


def optimize(
    company_id: UUID, proposal: Proposal, jobs: dict[UUID, Job], lanes: list[Lane]
) -> Report:
    minutes = {(lane.origin, lane.destination): lane.minutes for lane in lanes}
    choices = {}
    rejects = []
    for i, c in enumerate(proposal.candidates):
        item = evaluate(i, c, jobs.get(c.trip_id), company_id, minutes)
        if isinstance(item, Rejection):
            rejects.append(item)
        else:
            choices[i] = item
    model = cp_model.CpModel()
    take = {i: model.new_bool_var(f"take_{i}") for i in choices}
    edges = {i: {} for i in choices}
    gaps = False
    for i, j in combinations(choices, 2):
        reasons = conflict(choices[i], choices[j], jobs, minutes)
        if reasons:
            gaps |= "missing_reposition_duration" in reasons
            edges[i][j] = edges[j][i] = reasons
            model.add(take[i] + take[j] <= 1)
    profit = {i: int(c.expected_profit_pkr * 100) for i, c in choices.items()}
    greedy = []
    for i in sorted(choices, key=lambda k: -profit[k]):
        if not any(j in edges[i] for j in greedy):
            greedy.append(i)
    model.maximize(sum(profit[i] * var for i, var in take.items()))
    for i, var in take.items():
        model.add_hint(var, int(i in greedy))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 2
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    if status in (cp_model.MODEL_INVALID, cp_model.INFEASIBLE):
        raise RuntimeError("Unexpected solver failure for optional assignments")
    selected = greedy
    method = "greedy_fallback"

    def total(indices):
        return sum((choices[i].expected_profit_pkr for i in indices), Decimal("0.00"))

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        found = [i for i in choices if solver.value(take[i])]
        if total(found) >= total(greedy):
            selected = found
            method = "cp_sat"
    for i in choices:
        if i not in selected:
            reasons = sorted({r for j in selected for r in edges[i].get(j, [])})
            rejects.append(
                Rejection(
                    candidate_index=i,
                    reasons=reasons or ["not_selected"],
                    incomplete="missing_reposition_duration" in reasons,
                )
            )
    incomplete = gaps or any(r.incomplete for r in rejects)
    detail = (
        "Best proven total for the submitted, fully priced options under these constraints."
        if status == cp_model.OPTIMAL
        else "Feasible plan only. Optimality was not proven."
    )
    assumptions = [
        "PKR estimates include approach, repositioning and all other costs. No recorded expenses used or changed.",
        "Fixed trip windows. Drivers start at the truck. Same-city approach takes zero intercity minutes.",
        "Shared resources must reach later staging cities within the earlier window. Missing lanes prevent reuse.",
        "Greedy takes highest standalone profit first. No reservations created.",
    ]
    if gaps:
        detail += " Missing reposition durations limit resource reuse."
    if incomplete:
        detail += " Missing inputs restrict the comparison. Totals cover selected options only."
    known = bool(choices) or not incomplete
    if not known:
        detail = "No fully priced feasible option. Missing data prevents a profit comparison."
    return Report(
        status="incomplete" if incomplete else "complete",
        solver_status=solver.status_name(status),
        selection_method=method,
        selected=[choices[i] for i in selected],
        rejected=sorted(rejects, key=lambda r: r.candidate_index),
        expected_profit_pkr=total(selected) if known else None,
        baseline_profit_pkr=total(greedy) if known else None,
        baseline_indices=greedy,
        improvement_pkr=total(selected) - total(greedy) if known else None,
        assumptions=assumptions,
        explanation=detail,
    )
