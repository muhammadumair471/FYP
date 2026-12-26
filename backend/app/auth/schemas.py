from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

PublicRole = Literal["customer", "transporter"]
GlobalRole = Literal["customer", "transporter", "admin"]
CompanyRole = Literal["owner", "dispatcher", "driver"]


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize(cls, value):
        if not isinstance(value, str) or len(value) > 254 or "<" in value:
            raise ValueError("Invalid email")
        return value.strip().lower()


class Registration(Login):
    full_name: str = Field(min_length=1, max_length=120)
    initial_role: PublicRole
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("password")
    @classmethod
    def password_policy(cls, value):
        raw = value.get_secret_value()
        if len(raw.strip()) < 12 or len(set(raw)) < 4 or "\x00" in raw:
            raise ValueError("Choose a longer, less repetitive passphrase")
        return value

    @field_validator("full_name")
    @classmethod
    def name(cls, value):
        if not value.strip() or not value.isprintable():
            raise ValueError("Invalid name")
        return value.strip()


class Profile(BaseModel):
    id: UUID
    full_name: str
    email: str
    phone: str | None
    roles: list[GlobalRole]
    personal_carrier_id: UUID | None


class Membership(BaseModel):
    membership_id: UUID
    company_id: UUID
    carrier_id: UUID | None
    roles: list[CompanyRole]
    can_bid: bool


class Grants(BaseModel):
    global_roles: list[GlobalRole]
    memberships: list[Membership]


class Tokens(BaseModel):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int
    csrf_token: str
