from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.onboarding.router import Retry, Service
from app.onboarding.schemas import Page
from app.trips import schemas as schema
from app.trips.service import Dispatch

router = APIRouter(prefix="/companies/{company_id}", tags=["Private fleet dispatch"])


@router.get("/jobs")
def list_jobs(
    company_id: UUID, svc: Service, params: Annotated[schema.Jobs, Query()]
) -> Page[schema.JobView]:
    return Dispatch(svc, company_id).page("job", params)


@router.post("/jobs", status_code=201)
def create_job(
    company_id: UUID, svc: Service, retry: Retry, body: schema.Job
) -> schema.JobView:
    return Dispatch(svc, company_id).command("job", retry, body=body)


@router.get("/trips")
def list_trips(
    company_id: UUID, svc: Service, params: Annotated[schema.Trips, Query()]
) -> Page[schema.TripView]:
    return Dispatch(svc, company_id).page("trip", params)


@router.post("/trips", status_code=201)
def plan_trip(
    company_id: UUID, svc: Service, retry: Retry, body: schema.Plan
) -> schema.TripView:
    return Dispatch(svc, company_id).command("plan", retry, body=body)


@router.get("/trips/{trip_id}")
def read_trip(company_id: UUID, svc: Service, trip_id: UUID) -> schema.TripView:
    return Dispatch(svc, company_id).one("trip", trip_id)


@router.patch("/trips/{trip_id}")
def reschedule_trip(
    company_id: UUID, svc: Service, trip_id: UUID, retry: Retry, body: schema.Window
) -> schema.TripView:
    return Dispatch(svc, company_id).command("reschedule", retry, trip_id, body=body)


@router.get("/assignments")
def list_assignments(
    company_id: UUID, svc: Service, params: Annotated[schema.Assignments, Query()]
) -> Page[schema.AssignmentView]:
    return Dispatch(svc, company_id).page("assignment", params)


@router.post("/trips/{trip_id}/assignments", status_code=201)
def reserve_pair(
    company_id: UUID, svc: Service, trip_id: UUID, retry: Retry, body: schema.Reserve
) -> schema.AssignmentView:
    return Dispatch(svc, company_id).command("reserve", retry, trip_id, body=body)


@router.post("/assignments/{assignment_id}/replacements", status_code=201)
def replace_pair(
    company_id: UUID,
    svc: Service,
    assignment_id: UUID,
    retry: Retry,
    body: schema.Replacement,
) -> schema.AssignmentView:
    return Dispatch(svc, company_id).command("replace", retry, assignment_id, body=body)


@router.get("/my-trips/{trip_id}")
def driving_trip(company_id: UUID, svc: Service, trip_id: UUID) -> schema.DrivingTrip:
    return Dispatch(svc, company_id, driver=True).driving_trip(trip_id)


@router.get("/my-assignments")
def my_assignments(
    company_id: UUID, svc: Service, params: Annotated[schema.Mine, Query()]
) -> Page[schema.AssignmentView]:
    return Dispatch(svc, company_id, driver=True).page("mine", params)


@router.post("/assignments/{assignment_id}/acknowledge")
def acknowledge(
    company_id: UUID, svc: Service, assignment_id: UUID, retry: Retry
) -> schema.AssignmentView:
    return Dispatch(svc, company_id, driver=True).command("ack", retry, assignment_id)


@router.get("/trips/{trip_id}/events")
def trip_history(
    company_id: UUID,
    svc: Service,
    trip_id: UUID,
    params: Annotated[schema.History, Query()],
) -> Page[schema.EventView]:
    return Dispatch(svc, company_id).page("history", params, trip_id)


@router.post("/trips/{trip_id}/events", status_code=201)
def record_milestone(
    company_id: UUID, svc: Service, trip_id: UUID, retry: Retry, body: schema.Milestone
) -> schema.EventView:
    return Dispatch(svc, company_id, driver=True).command(
        "event", retry, trip_id, body=body
    )


@router.post("/trips/{trip_id}/cancel")
def cancel_internal_trip(
    company_id: UUID, svc: Service, trip_id: UUID, retry: Retry, body: schema.Reason
) -> schema.TripView:
    return Dispatch(svc, company_id).command("cancel", retry, trip_id, body=body)


@router.post("/trips/{trip_id}/certify")
def certify_costs(
    company_id: UUID, svc: Service, trip_id: UUID, retry: Retry
) -> schema.Certificate:
    return Dispatch(svc, company_id).command("certify", retry, trip_id)


@router.post("/trips/{trip_id}/close")
def close_trip(
    company_id: UUID, svc: Service, trip_id: UUID, retry: Retry
) -> schema.TripView:
    return Dispatch(svc, company_id).command("close", retry, trip_id)


@router.post("/trips/{trip_id}/reopen")
def reopen_trip(
    company_id: UUID, svc: Service, trip_id: UUID, retry: Retry, body: schema.Reason
) -> schema.TripView:
    return Dispatch(svc, company_id).command("reopen", retry, trip_id, body=body)
