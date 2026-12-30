from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import DATERANGE, Range
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class PersonalVehicle(Record, Base):
    __tablename__ = "personal_vehicles"
    __table_args__ = (
        sa.CheckConstraint(
            "btrim(body_type) <> '' AND body_type !~ '[[:cntrl:]]'",
            name="ck_personal_vehicles_body_type",
        ),
        sa.CheckConstraint(
            "cargo_length_ft > 0 AND cargo_length_ft < 1000",
            name="ck_personal_vehicles_cargo_length",
        ),
        sa.CheckConstraint(
            "verification_status IN ('pending','verified','rejected')",
            name="ck_personal_vehicles_verification",
        ),
        sa.Index(
            "personal_vehicles_normalized",
            "user_id",
            sa.text("upper(regexp_replace(registration, '[ -]', '', 'g'))"),
            unique=True,
            postgresql_where=sa.text("deleted_at IS NULL"),
        ),
        sa.CheckConstraint(
            "capacity_kg > 0 AND capacity_kg < 'Infinity'",
            name="ck_personal_vehicles_capacity_kg",
        ),
        sa.CheckConstraint(
            "NOT isempty(available_dates)", name="ck_personal_vehicles_available_dates"
        ),
        sa.CheckConstraint(
            "status IN ('available', 'unavailable', 'retired')",
            name="ck_personal_vehicles_status",
        ),
        sa.UniqueConstraint("user_id", "id"),
        sa.Index(
            "personal_vehicles_i1",
            "user_id",
            "registration",
            unique=True,
            postgresql_where=sa.text("deleted_at IS NULL"),
        ),
        sa.Index(
            "personal_vehicles_i2", "user_id", "category_id", "status", "capacity_kg"
        ),
    )

    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    category_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("dispatch.vehicle_categories.id")
    )
    registration: Mapped[str] = mapped_column(sa.Text)
    body_type: Mapped[str | None] = mapped_column(sa.String(60))
    cargo_length_ft: Mapped[Decimal | None] = mapped_column(sa.Numeric(5, 2))
    capacity_kg: Mapped[Decimal] = mapped_column(sa.Numeric(12, 3))
    city_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.locations.id"))
    available_dates: Mapped[Range[date]] = mapped_column(DATERANGE)
    verification_status: Mapped[str] = mapped_column(
        sa.Text, server_default=sa.text("'pending'")
    )
    status: Mapped[str] = mapped_column(sa.Text)
    deleted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    user = relationship("User", foreign_keys=[user_id])
    category = relationship("VehicleCategory", foreign_keys=[category_id])
    city = relationship("Location", foreign_keys=[city_id])

    documents = relationship("PersonalVehicleDocument", viewonly=True)
