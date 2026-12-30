import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    model_validator,
)

from app.onboarding.schemas import Paging


def identifier(value: str):
    normalized = value.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9 -]{0,39}", normalized):
        raise ValueError("Invalid identifier")
    return normalized


def numeric(value):
    if isinstance(value, bool) or not re.fullmatch(
        r"[0-9]{1,9}(?:\.[0-9]{1,3})?", str(value)
    ):
        raise ValueError("Use kilograms with at most three decimals")
    return value


def calendar(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        raise ValueError("Use YYYY-MM-DD")
    return value


Kg = Annotated[
    Decimal,
    Field(gt=0, max_digits=12, decimal_places=3, allow_inf_nan=False),
    BeforeValidator(numeric),
]
Day = Annotated[date, BeforeValidator(calendar)]
Identifier = Annotated[str, AfterValidator(identifier)]
VehicleState = Literal["available", "unavailable", "maintenance"]
DriverState = Literal["available", "off_duty", "suspended"]
Verification = Literal["pending", "verified", "rejected"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def valid(self):
        if not self.model_fields_set or any(
            getattr(self, k) is None for k in self.model_fields_set
        ):
            raise ValueError("Supply non-null fields")
        return self


def cargo_length(value):
    if not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,2})?", str(value)):
        raise ValueError("Use feet with up to two decimal places")
    return value


class VehicleEdit(Input):
    body_type: str | None = Field(
        None, min_length=1, max_length=60, pattern=r"^[^\x00-\x1f\x7f]+$"
    )
    cargo_length_ft: (
        Annotated[
            Decimal,
            Field(gt=0, lt=1000, decimal_places=2),
            BeforeValidator(cargo_length),
        ]
        | None
    ) = None

    @model_validator(mode="after")
    def clean_body(self):
        if self.body_type is not None:
            self.body_type = self.body_type.strip()
            if not self.body_type:
                raise ValueError("Supply a truck body type")
        return self

    registration: Identifier | None = None
    category_id: UUID | None = None
    capacity_kg: Kg | None = None
    city_id: UUID | None = None
    available_from: Day | None = None
    available_until: Day | None = None
    status: VehicleState | None = None


class VehicleCreate(VehicleEdit):
    registration: Identifier
    category_id: UUID
    capacity_kg: Kg
    city_id: UUID
    available_from: Day
    available_until: Day
    status: VehicleState = "available"


class DriverEdit(Input):
    license_number: Identifier | None = None
    status: DriverState | None = None


class DriverCreate(DriverEdit):
    user_id: UUID
    license_number: Identifier
    status: DriverState = "available"


class VehicleFilter(Paging):
    category_id: UUID | None = None
    city_id: UUID | None = None
    status: VehicleState | None = None
    min_capacity_kg: Kg | None = None


class DriverFilter(Paging):
    status: DriverState | None = None


class Cities(Paging):
    city: str | None = Field(None, min_length=1, max_length=100)
    province: str | None = Field(None, min_length=1, max_length=100)


class City(BaseModel):
    id: UUID
    city: str
    province: str


class Category(BaseModel):
    id: UUID
    label: str
    status: str


class Document(BaseModel):
    id: UUID
    mime_type: str
    kind: str
    size_bytes: int
    status: str
    expires_on: date | None


class VehicleView(BaseModel):
    body_type: str | None = None
    cargo_length_ft: Decimal | None = None
    id: UUID
    company_id: UUID | None = None
    user_id: UUID | None = None
    registration: str
    category_id: UUID
    capacity_kg: Decimal
    city_id: UUID
    available_from: date | None
    available_until: date | None
    status: str
    verification_status: Verification
    document_ids: list[UUID] | None = None


class DriverView(BaseModel):
    id: UUID
    company_id: UUID
    user_id: UUID
    display_name: str
    phone: str | None = None
    email: str | None = None
    status: str
    license_status: Verification
    document_ids: list[UUID] | None = None


class Payload(Input):
    weight_kg: Kg


class Fit(BaseModel):
    vehicle_id: UUID
    weight_kg: Decimal
    capacity_kg: Decimal
