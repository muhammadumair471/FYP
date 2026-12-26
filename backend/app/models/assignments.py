from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import SLOT, Record


class Assignment(Record, Base):
    __tablename__ = "assignments"
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('reserved', 'acknowledged', 'working', 'released', 'completed', 'cancelled')",
            name="ck_assignments_status",
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "trip_id"],
            ["dispatch.trips.company_id", "dispatch.trips.id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["dispatch.vehicles.company_id", "dispatch.vehicles.id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "driver_id"],
            ["dispatch.drivers.company_id", "dispatch.drivers.id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "assigned_by"],
            ["dispatch.company_members.company_id", "dispatch.company_members.user_id"],
        ),
        ExcludeConstraint(
            ("company_id", "="),
            ("vehicle_id", "="),
            ("window_", "&&"),
            using="gist",
            where=sa.text("status IN ('reserved','acknowledged','working')"),
            name="ex_assignments_vehicle_id",
        ),
        ExcludeConstraint(
            ("company_id", "="),
            ("driver_id", "="),
            ("window_", "&&"),
            using="gist",
            where=sa.text("status IN ('reserved','acknowledged','working')"),
            name="ex_assignments_driver_id",
        ),
        sa.Index(
            "assignments_i1",
            "company_id",
            "trip_id",
            unique=True,
            postgresql_where=sa.text("status IN ('reserved','acknowledged','working')"),
        ),
        sa.Index("assignments_i2", "company_id", "driver_id", "status"),
        sa.Index("assignments_i3", "company_id", "trip_id"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    trip_id: Mapped[UUID] = mapped_column()
    vehicle_id: Mapped[UUID] = mapped_column()
    driver_id: Mapped[UUID] = mapped_column()
    assigned_by: Mapped[UUID] = mapped_column()
    window_: Mapped[Range[datetime]] = mapped_column(SLOT)
    status: Mapped[str] = mapped_column(sa.Text)

    company = relationship("Company", foreign_keys=[company_id])
    trip = relationship(
        "Trip",
        foreign_keys="[Assignment.company_id, Assignment.trip_id]",
        viewonly=True,
    )
    vehicle = relationship(
        "Vehicle",
        foreign_keys="[Assignment.company_id, Assignment.vehicle_id]",
        viewonly=True,
    )
    driver = relationship(
        "Driver",
        foreign_keys="[Assignment.company_id, Assignment.driver_id]",
        viewonly=True,
    )
    assigned_by_member = relationship(
        "CompanyMember",
        foreign_keys="[Assignment.company_id, Assignment.assigned_by]",
        viewonly=True,
    )
