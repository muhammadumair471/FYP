from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.expenses import schemas as s
from app.expenses.service import Ledger
from app.onboarding.router import Retry, Service
from app.onboarding.schemas import Page

router = APIRouter(prefix="/companies/{company_id}", tags=["Trip expenses and profit"])


@router.post("/trips/{trip_id}/expenses", status_code=201)
def submit_expense(
    company_id: UUID, trip_id: UUID, body: s.Cost, svc: Service, retry: Retry
) -> s.Entry:
    return Ledger(svc, company_id).write("create", trip_id, body, retry)


@router.get("/expenses")
def list_expenses(
    company_id: UUID, svc: Service, params: Annotated[s.Filters, Query()]
) -> Page[s.Entry]:
    return Ledger(svc, company_id).page(params)


@router.get("/expenses/{expense_id}")
def expense_detail(company_id: UUID, expense_id: UUID, svc: Service) -> s.Entry:
    return Ledger(svc, company_id).one(expense_id)


@router.post("/expenses/{expense_id}/corrections", status_code=201)
def correct_expense(
    company_id: UUID, expense_id: UUID, body: s.Correction, svc: Service, retry: Retry
) -> s.Entry:
    return Ledger(svc, company_id).write("correct", expense_id, body, retry)


@router.post("/expenses/{expense_id}/decision")
def decide_expense(
    company_id: UUID, expense_id: UUID, body: s.Decision, svc: Service, retry: Retry
) -> s.Entry:
    return Ledger(svc, company_id, owner=True).write(
        "decision", expense_id, body, retry
    )


@router.get("/trips/{trip_id}/profit")
def trip_profit(company_id: UUID, trip_id: UUID, svc: Service) -> s.TripProfit:
    return Ledger(svc, company_id, owner=True).trip(trip_id)


@router.get("/fleet/profit")
def fleet_profit(
    company_id: UUID, svc: Service, params: Annotated[s.FleetFilter, Query()]
) -> s.FleetProfit:
    return Ledger(svc, company_id, owner=True).fleet(params)
