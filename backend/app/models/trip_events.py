from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class TripEvent(Record, Base):
    __tablename__ = "trip_events"
    __table_args__ = (
        sa.CheckConstraint(
            "event IN ('planned', 'assigned', 'acknowledged', 'pickup_started', 'issue_reported', 'picked_up', 'in_transit', 'delay', 'delivered', 'closed', 'reopened', 'cancelled')",
            name="ck_trip_events_event",
        ),
        sa.CheckConstraint(
            "proof IS NULL OR (event='delivered' AND jsonb_typeof(proof)='object')",
            name="ck_trip_events_proof",
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "trip_id"],
            ["dispatch.trips.company_id", "dispatch.trips.id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "actor_id"],
            ["dispatch.company_members.company_id", "dispatch.company_members.user_id"],
        ),
        sa.Index("trip_events_i1", "company_id", "trip_id", "occurred_at"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    trip_id: Mapped[UUID] = mapped_column()
    actor_id: Mapped[UUID] = mapped_column()
    event: Mapped[str] = mapped_column(sa.Text)
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    proof: Mapped[dict | None] = mapped_column(JSONB)
    notes: Mapped[str | None] = mapped_column(sa.Text)

    company = relationship("Company", foreign_keys=[company_id])
    trip = relationship(
        "Trip", foreign_keys="[TripEvent.company_id, TripEvent.trip_id]", viewonly=True
    )
    actor = relationship(
        "CompanyMember",
        foreign_keys="[TripEvent.company_id, TripEvent.actor_id]",
        viewonly=True,
    )
