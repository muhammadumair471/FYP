from datetime import datetime
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import SLOT, Record


class Trip(Record, Base):
    __tablename__ = "trips"
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('planned', 'assigned', 'acknowledged', 'pickup_started', 'picked_up', 'in_transit', 'delivered', 'closed', 'cancelled')",
            name="ck_trips_status",
        ),
        sa.CheckConstraint(
            "actual_km >= 0 AND actual_km < 'Infinity'", name="ck_trips_actual_km"
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "internal_job_id"],
            ["dispatch.internal_jobs.company_id", "dispatch.internal_jobs.id"],
        ),
        sa.CheckConstraint(
            "(booking_id IS NOT NULL)=(carrier_id IS NOT NULL) AND num_nonnulls(booking_id,internal_job_id)=1",
            name="ck_trips_rule",
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "carrier_id"],
            ["dispatch.carriers.company_id", "dispatch.carriers.id"],
        ),
        sa.ForeignKeyConstraint(
            ["booking_id", "carrier_id"],
            ["dispatch.bookings.id", "dispatch.bookings.carrier_id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "certified_by"],
            ["dispatch.company_members.company_id", "dispatch.company_members.user_id"],
        ),
        sa.CheckConstraint(
            "(certified_by IS NULL)=(certified_at IS NULL) AND (status <> 'closed' OR certified_at IS NOT NULL)",
            name="ck_trips_consistency",
        ),
        sa.UniqueConstraint("company_id", "internal_job_id"),
        sa.Index("trips_i1", "company_id", "status", "created_at"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    booking_id: Mapped[UUID | None] = mapped_column(unique=True)
    carrier_id: Mapped[UUID | None] = mapped_column()
    internal_job_id: Mapped[UUID | None] = mapped_column()
    window_: Mapped[Range[datetime]] = mapped_column(SLOT)
    status: Mapped[str] = mapped_column(sa.Text)
    actual_km: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 3))
    certified_by: Mapped[UUID | None] = mapped_column()
    certified_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    company = relationship("Company", foreign_keys=[company_id])
    internal_job = relationship(
        "InternalJob",
        foreign_keys="[Trip.company_id, Trip.internal_job_id]",
        viewonly=True,
    )
    carrier = relationship(
        "Carrier", foreign_keys="[Trip.company_id, Trip.carrier_id]", viewonly=True
    )
    booking = relationship(
        "Booking", foreign_keys="[Trip.booking_id, Trip.carrier_id]", viewonly=True
    )
    certified_by_member = relationship(
        "CompanyMember",
        foreign_keys="[Trip.company_id, Trip.certified_by]",
        viewonly=True,
    )
    assignments = relationship(
        "Assignment",
        foreign_keys="[Assignment.company_id,Assignment.trip_id]",
        viewonly=True,
    )
    expenses = relationship(
        "Expense", foreign_keys="[Expense.company_id,Expense.trip_id]", viewonly=True
    )
    events = relationship(
        "TripEvent",
        foreign_keys="[TripEvent.company_id,TripEvent.trip_id]",
        viewonly=True,
    )
