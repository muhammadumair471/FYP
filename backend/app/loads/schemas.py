from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.fleet.schemas import Day, Kg
from app.onboarding.schemas import Paging

Status = Literal["draft", "open", "cancelled", "booked", "expired"]
Goods = Literal[
    "general",
    "food",
    "agriculture",
    "textiles",
    "machinery",
    "construction",
    "furniture",
    "electronics",
    "other",
]
Address = Annotated[
    str, StringConstraints(min_length=1, max_length=300, pattern=r"^[^\x00-\x1f\x7f]+$")
]
Measurement = Annotated[float, Field(gt=0, le=100000, allow_inf_nan=False, strict=True)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Coordinates(Input):
    lat: float = Field(ge=-90, le=90, strict=True, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, strict=True, allow_inf_nan=False)


class Dimensions(Input):
    length: Measurement
    width: Measurement
    height: Measurement


class Draft(Input):
    pickup_id: UUID | None = None
    pickup_address: Address | None = None
    pickup_coordinates: Coordinates | None = None
    destination_id: UUID | None = None
    destination_address: Address | None = None
    destination_coordinates: Coordinates | None = None
    pickup_date: Day | None = None
    pickup_start: AwareDatetime | None = None
    pickup_end: AwareDatetime | None = None
    goods_category: Goods | None = None
    goods_type: str | None = Field(
        None, min_length=1, max_length=500, pattern=r"^[^\x00]+$"
    )
    weight_kg: Kg | None = None
    dimensions_cm: Dimensions | None = None
    category_id: UUID | None = None
    notes: str | None = Field(None, max_length=1500, pattern=r"^[^\x00]*$")
    budget_pkr: Decimal | None = Field(
        None, gt=0, max_digits=16, decimal_places=2, allow_inf_nan=False
    )

    @field_validator("pickup_start", "pickup_end", mode="before")
    @classmethod
    def timestamp(cls, value):
        if value is not None and (not isinstance(value, str) or "T" not in value):
            raise ValueError("Use an ISO timestamp with an offset")
        return value


class Edit(Draft):
    @model_validator(mode="after")
    def changed(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one change")
        return self


class Cancel(Input):
    reason: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00]+$")


class Cancelled(BaseModel):
    id: UUID
    status: Literal["cancelled"]


class Summary(BaseModel):
    id: UUID
    pickup_id: UUID | None
    destination_id: UUID | None
    pickup_date: date | None
    pickup_start: datetime | None
    pickup_end: datetime | None
    goods_category: Goods | None
    weight_kg: Decimal | None
    dimensions_cm: Dimensions | None
    category_id: UUID | None


class Listing(Summary):
    status: Literal["open"] = "open"
    pickup_area: Coordinates | None
    destination_area: Coordinates | None


class Shipment(Summary):
    pickup_address: str | None
    destination_address: str | None
    pickup_coordinates: Coordinates | None
    destination_coordinates: Coordinates | None
    goods_type: str | None
    notes: str | None
    budget_pkr: Decimal | None
    status: Status
    cancellation_reason: str | None


class Photo(BaseModel):
    id: UUID
    position: int
    mime_type: str
    size_bytes: int
    status: str


class Search(Paging):
    pickup_id: UUID | None = None
    destination_id: UUID | None = None
    category_id: UUID | None = None
    pickup_date: Day | None = None


class Discovery(Search):
    min_weight_kg: Kg | None = None
    max_weight_kg: Kg | None = None
    sort: Literal["newest", "pickup_asc", "weight_asc", "weight_desc"] = "newest"

    @model_validator(mode="after")
    def interval(self):
        if (
            self.min_weight_kg
            and self.max_weight_kg
            and self.min_weight_kg > self.max_weight_kg
        ):
            raise ValueError("Invalid weight range")
        return self


class History(Search):
    status: Status | None = None
