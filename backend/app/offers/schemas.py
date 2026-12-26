import re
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

from app.onboarding.schemas import Paging

Status = Literal[
    "submitted",
    "superseded",
    "withdrawn",
    "accepted",
    "declined",
    "expired",
    "cancelled",
]
Sort = Literal["price_asc", "price_desc", "newest"]


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    price_pkr: Decimal = Field(
        gt=0, max_digits=16, decimal_places=2, allow_inf_nan=False
    )
    currency: Literal["PKR"] = "PKR"
    estimated_pickup: AwareDatetime
    estimated_delivery: AwareDatetime
    message: str | None = Field(
        None,
        min_length=1,
        max_length=1000,
        pattern=r"^[^\x00]+$",
        description="Optional quotation notes for the customer",
    )

    @field_validator("price_pkr", mode="before")
    @classmethod
    def money(cls, value):
        if not re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,2})?", str(value)):
            raise ValueError("Use positive PKR with at most two decimals")
        return value

    @field_validator("estimated_pickup", "estimated_delivery", mode="before")
    @classmethod
    def iso(cls, value):
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("Use an ISO timestamp with an offset")
        return value

    @model_validator(mode="after")
    def chronological(self):
        if self.estimated_delivery <= self.estimated_pickup:
            raise ValueError("Delivery must follow pickup")
        return self


class Revision(Quote):
    expected_revision: int = Field(strict=True, gt=0, le=2147483647)


class OfferView(BaseModel):
    id: UUID
    load_id: UUID
    carrier_id: UUID
    carrier_name: str
    verification_status: Literal["pending", "verified", "rejected"] | None = None
    price_pkr: Decimal
    currency: Literal["PKR"]
    estimated_pickup: datetime | None
    estimated_delivery: datetime | None
    message: str | None
    revision: int
    status: Status
    created_at: datetime

    @field_validator("message", "carrier_name")
    @classmethod
    def hide_contacts(cls, value):
        if not value:
            return value
        return re.sub(
            r"(?i)\S+@\S+|(?:https?://|www\.)\S+|\+?\d(?:[\s().-]*\d){6,}",
            "[contact hidden]",
            value,
        )


class Withdrawn(BaseModel):
    id: UUID
    status: Literal["withdrawn"]


class Comparison(Paging):
    status: Status | None = None
    sort: Sort = "price_asc"


class Mine(Comparison):
    load_id: UUID | None = None
    sort: Sort = "newest"
