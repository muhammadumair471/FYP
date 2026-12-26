from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from app.bookings.schemas import Input
from app.offers.schemas import Quote
from app.onboarding.schemas import Paging

JobState = Literal["open", "planned", "completed", "cancelled"]
TripState = Literal[
    "planned",
    "assigned",
    "acknowledged",
    "pickup_started",
    "picked_up",
    "in_transit",
    "delivered",
    "closed",
    "cancelled",
]
AssignmentState = Literal[
    "reserved", "acknowledged", "working", "released", "completed", "cancelled"
]


class Job(Input):
    pickup_id: UUID
    destination_id: UUID
    category_id: UUID
    pickup_date: date
    goods_type: str = Field(min_length=1, max_length=200, pattern=r"^[^\x00]+$")
    weight_kg: Decimal = Field(
        gt=0, max_digits=12, decimal_places=3, allow_inf_nan=False
    )
    revenue_pkr: Decimal | None = Field(
        None, ge=0, max_digits=16, decimal_places=2, allow_inf_nan=False
    )

    @field_validator("pickup_date", mode="before")
    @classmethod
    def day(cls, value):
        if isinstance(value, str):
            return date.fromisoformat(value)
        if type(value) is date:
            return value
        raise ValueError("Expected a date")


class JobView(Job):
    id: UUID
    status: JobState


class Window(Input):
    start_at: AwareDatetime
    end_at: AwareDatetime

    @field_validator("start_at", "end_at", mode="before")
    @classmethod
    def iso(cls, v):
        return v if isinstance(v, datetime) else Quote.iso(v)

    @model_validator(mode="after")
    def ordered(self):
        if self.start_at >= self.end_at:
            raise ValueError("Invalid range")
        return self


class Plan(Window):
    booking_id: UUID | None = None
    internal_job_id: UUID | None = None

    @model_validator(mode="after")
    def source(self):
        if bool(self.booking_id) == bool(self.internal_job_id):
            raise ValueError("Expected one source")
        return self


class TripView(Plan):
    id: UUID
    company_id: UUID
    status: TripState


class Reserve(Window):
    driver_id: UUID
    vehicle_id: UUID


class Reason(Input):
    reason: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00]+$")


class Replacement(Reserve, Reason):
    pass


class AssignmentView(Reserve):
    id: UUID
    trip_id: UUID
    status: AssignmentState


class DrivingTrip(Window):
    id: UUID
    status: TripState
    vehicle_id: UUID
    pickup_id: UUID | None
    destination_id: UUID | None
    weight_kg: Decimal


class Proof(Input):
    content_type: Literal["image/jpeg", "image/png", "image/webp"]
    size_bytes: int = Field(gt=0, le=5242880, strict=True)
    sha256: str = Field(pattern="^[a-f0-9]{64}$")


class Milestone(Input):
    proof: Proof | None = None

    @model_validator(mode="after")
    def proof_only_at_delivery(self):
        if self.proof and self.event != "delivered":
            raise ValueError("Delivery only")
        return self

    event: Literal[
        "pickup_started",
        "issue_reported",
        "picked_up",
        "in_transit",
        "delay",
        "delivered",
    ]
    occurred_at: AwareDatetime
    notes: str | None = Field(None, min_length=1, max_length=500, pattern=r"^[^\x00]+$")

    @field_validator("occurred_at", mode="before")
    @classmethod
    def iso(cls, v):
        return Quote.iso(v)


class EventView(BaseModel):
    proof: Proof | None = None
    id: UUID
    trip_id: UUID
    event: str
    occurred_at: datetime
    notes: str | None


class Certificate(BaseModel):
    trip_id: UUID
    certified_at: datetime


class Jobs(Paging):
    status: JobState | None = None
    pickup_date: date | None = None


class Resources(Paging):
    driver_id: UUID | None = None
    vehicle_id: UUID | None = None


class Trips(Resources):
    status: TripState | None = None
    from_at: AwareDatetime | None = Field(None, alias="from")
    to: AwareDatetime | None = None

    @model_validator(mode="after")
    def ordered(self):
        if self.from_at and self.to and self.from_at >= self.to:
            raise ValueError("Invalid range")
        return self


class Assignments(Resources):
    status: AssignmentState | None = None
    trip_id: UUID | None = None


class Mine(Paging):
    status: AssignmentState | None = None


class History(Paging):
    @property
    def sort(self):
        return "occurred"
