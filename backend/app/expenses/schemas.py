from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.bookings.schemas import Input
from app.offers.schemas import Quote
from app.onboarding.schemas import Paging
from app.trips.schemas import Reason

Kind = Literal[
    "fuel",
    "driver",
    "tolls",
    "maintenance",
    "handling",
    "lodging",
    "empty_return",
    "other",
]
State = Literal["pending", "approved", "rejected", "superseded"]


class Receipt(Input):
    content_type: Literal["image/jpeg", "image/png", "image/webp", "application/pdf"]
    size_bytes: int = Field(gt=0, le=5242880, strict=True)
    sha256: str = Field(pattern="^[a-f0-9]{64}$")


class Cost(Input):
    kind: Kind
    amount_pkr: Decimal = Field(
        gt=0, max_digits=16, decimal_places=2, allow_inf_nan=False
    )
    incurred_on: date
    notes: str | None = Field(
        None, min_length=1, max_length=1000, pattern=r"^[^\x00]+$"
    )
    receipt: Receipt | None = None

    @field_validator("amount_pkr", mode="before")
    @classmethod
    def money(cls, value):
        return Quote.money(value)

    @field_validator("incurred_on", mode="before")
    @classmethod
    def day(cls, value):
        if type(value) is date:
            return value
        if isinstance(value, str) and len(value) == 10 and value[4] == value[7] == "-":
            return date.fromisoformat(value)
        raise ValueError("Expected YYYY-MM-DD")


class Correction(Cost, Reason):
    pass


class Decision(Reason):
    decision: Literal["approved", "rejected"]


class Entry(Cost):
    id: UUID
    trip_id: UUID
    submitted_by: UUID
    status: State
    superseded_status: State | None
    decided_by: UUID | None
    decision_reason: str | None
    correction_reason: str | None
    replaces_id: UUID | None
    created_at: datetime


class Period(Input):
    from_date: date | None = Field(None, alias="from")
    to: date | None = None

    @model_validator(mode="after")
    def ordered(self):
        if self.from_date and self.to and self.from_date > self.to:
            raise ValueError("Invalid reporting period")
        return self


class Filters(Period, Paging):
    trip_id: UUID | None = None
    kind: Kind | None = None
    status: State | None = None


class FleetFilter(Period):
    vehicle_id: UUID | None = None
    driver_id: UUID | None = None


class TripProfit(BaseModel):
    trip_id: UUID
    source: Literal["booking", "internal_job"]
    revenue_pkr: Decimal | None
    approved_pkr: Decimal
    pending_pkr: Decimal
    expenses_pkr: Decimal | None
    breakdown_pkr: dict[Kind, Decimal]
    net_profit_pkr: Decimal | None
    margin_percent: Decimal | None
    certified_at: datetime | None
    status: Literal["incomplete", "certified", "final"]
    warnings: list[str]


class FleetProfit(BaseModel):
    finalized_count: int
    incomplete_count: int
    revenue_pkr: Decimal | None
    expenses_pkr: Decimal | None
    profit_pkr: Decimal | None
    margin_percent: Decimal | None
