from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.auth.schemas import CompanyRole, PublicRole

Phone = Annotated[
    str,
    StringConstraints(
        min_length=7, max_length=30, pattern=r"^\+?[0-9][0-9 ()-]*[0-9]$"
    ),
]
Name = Annotated[
    str, StringConstraints(min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$")
]
Area = Annotated[
    str, StringConstraints(min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$")
]
State = Literal["active", "invited", "revoked"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("contact_phone", "phone", check_fields=False)
    @classmethod
    def digits(cls, value):
        if value and not 7 <= sum(c.isdigit() for c in value) <= 15:
            raise ValueError("Invalid phone")
        return value

    @field_validator("contact_email", "email", mode="before", check_fields=False)
    @classmethod
    def normalize(cls, value):
        if value is None:
            return None
        if not isinstance(value, str) or "<" in value or len(value) > 254:
            raise ValueError("Invalid email")
        return value.strip().lower()


class EditProfile(Input):
    full_name: Name | None = None
    phone: Phone | None = None

    @model_validator(mode="after")
    def supplied(self):
        if not self.model_fields_set or (
            "full_name" in self.model_fields_set and self.full_name is None
        ):
            raise ValueError("Supply name or phone")
        return self


class Activation(Input):
    role: PublicRole


class CompanyPatch(Input):
    name: Name | None = None
    contact_email: EmailStr | None = None
    contact_phone: Phone | None = None
    address: str | None = Field(
        None, min_length=1, max_length=300, pattern=r"^[^\x00-\x1f\x7f]+$"
    )
    operating_areas: list[Area] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def valid(self):
        if not self.model_fields_set or (
            "name" in self.model_fields_set and self.name is None
        ):
            raise ValueError("Provide a company change")
        if len({item.casefold() for item in self.operating_areas}) != len(
            self.operating_areas
        ):
            raise ValueError("Duplicate area")
        return self


class CompanyCreate(CompanyPatch):
    name: Name


class CompanyView(BaseModel):
    id: UUID
    name: str
    carrier_id: UUID
    status: Literal["active"]
    contact_phone: str | None
    contact_email: str | None
    address: str | None
    operating_areas: list[str]
    verification_status: Literal["pending", "verified", "rejected"]


class Flags(Input):
    is_owner: StrictBool
    is_driver: StrictBool
    is_dispatcher: StrictBool
    can_bid: StrictBool

    @model_validator(mode="after")
    def nonempty(self):
        if not any((self.is_owner, self.is_dispatcher, self.is_driver, self.can_bid)):
            raise ValueError("At least one permission required")
        return self


class Invite(Flags):
    email: EmailStr
    is_owner: StrictBool = False
    is_driver: StrictBool = False
    is_dispatcher: StrictBool = False
    can_bid: StrictBool = False


class Permissions(BaseModel):
    company_id: UUID
    is_owner: bool
    is_driver: bool
    is_dispatcher: bool
    can_bid: bool


class Member(Permissions):
    id: UUID
    user_id: UUID
    status: State


class Invitation(Permissions):
    membership_id: UUID
    company_name: str


class Paging(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit: int = Field(default=25, ge=1, le=100)
    cursor: str | None = Field(None, min_length=1, max_length=2048)


class Companies(Paging):
    status: Literal["active"] = "active"


class Roster(Paging):
    status: State | None = None
    role: CompanyRole | None = None


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    next_cursor: str | None
