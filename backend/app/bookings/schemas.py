from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.offers.schemas import Quote
from app.onboarding.schemas import Paging

Status = Literal["confirmed", "scheduled", "in_transit", "delivered", "cancelled"]
Track = Literal["progress", "arrangement", "cancellation"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Acceptance(Input):
    load_id: UUID
    expected_revision: int = Field(gt=0, le=2147483647, strict=True)
    expected_price_pkr: Decimal = Field(
        gt=0, max_digits=16, decimal_places=2, allow_inf_nan=False
    )

    @field_validator("expected_price_pkr", mode="before")
    @classmethod
    def price(cls, value):
        return Quote.money(value)


class Schedule(Input):
    vehicle_id: UUID
    start_at: AwareDatetime
    end_at: AwareDatetime

    @field_validator("start_at", "end_at", mode="before")
    @classmethod
    def iso(cls, value):
        return Quote.iso(value)

    @model_validator(mode="after")
    def ordered(self):
        if self.start_at >= self.end_at:
            raise ValueError("End must follow start")
        return self


class Arrangement(Input):
    event: Literal["proposed", "agreed", "rejected"]
    summary: (
        Literal["Direct arrangement", "Direct at pickup", "Direct at delivery"] | None
    ) = None


class Cancellation(Input):
    event: Literal["requested", "approved", "rejected"]
    reason: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00]+$")


class Progress(Input):
    event: Literal["in_transit", "delayed", "delivered"]
    summary: str | None = Field(
        None, min_length=1, max_length=500, pattern=r"^[^\x00]+$"
    )


class Terms(BaseModel):
    pickup_id: UUID | None = None
    destination_id: UUID | None = None
    pickup_date: str | None = None
    pickup_start: datetime | None = None
    pickup_end: datetime | None = None
    weight_kg: Decimal | None = None
    category_id: UUID | None = None
    goods_category: str | None = None
    dimensions_cm: dict[str, float] | None = None
    revision: int | None = None
    estimated_pickup: datetime | None = None
    estimated_delivery: datetime | None = None
    currency: Literal["PKR"] = "PKR"


class BookingView(BaseModel):
    id: UUID
    load_id: UUID
    offer_id: UUID
    carrier_id: UUID
    agreed_pkr: Decimal
    terms: Terms
    payment_mode: Literal["offline_direct"]
    status: Status
    arrangement: Literal["unarranged", "proposed", "agreed"]
    cancellation: Literal["none", "requested", "approved"]


class Event(BaseModel):
    id: UUID
    seq: int
    party: Literal["customer", "carrier", "system"]
    track: Track
    event: str
    summary: str | None
    created_at: datetime


class BookingFilter(Paging):
    load_id: UUID | None = None
    status: Status | None = None


class EventFilter(Paging):
    track: Track | None = None

    @property
    def sort(self):
        return "sequence"
