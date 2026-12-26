from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class BookingEvent(Record, Base):
    __tablename__ = "booking_events"
    __table_args__ = (
        sa.CheckConstraint("seq > 0", name="ck_booking_events_seq"),
        sa.CheckConstraint(
            "party IN ('customer', 'carrier', 'system')", name="ck_booking_events_party"
        ),
        sa.CheckConstraint(
            "track IN ('arrangement', 'cancellation', 'progress')",
            name="ck_booking_events_track",
        ),
        sa.CheckConstraint(
            "event IN ('proposed', 'agreed', 'rejected', 'requested', 'approved', 'confirmed', 'scheduled', 'picked_up', 'in_transit', 'delayed', 'delivered')",
            name="ck_booking_events_event",
        ),
        sa.CheckConstraint(
            "(track='arrangement' AND event IN ('proposed','agreed','rejected')) OR (track='cancellation' AND event IN ('requested','approved','rejected')) OR (track='progress' AND event IN ('confirmed','scheduled','picked_up','in_transit','delayed','delivered'))",
            name="ck_booking_events_rule",
        ),
        sa.UniqueConstraint("booking_id", "seq"),
        sa.Index("booking_events_i1", "booking_id", "track", "seq"),
    )

    booking_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.bookings.id"))
    seq: Mapped[int] = mapped_column()
    actor_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    party: Mapped[str] = mapped_column(sa.Text)
    track: Mapped[str] = mapped_column(sa.Text)
    event: Mapped[str] = mapped_column(sa.Text)
    summary: Mapped[str | None] = mapped_column(sa.Text)

    booking = relationship("Booking", foreign_keys=[booking_id])
    actor = relationship("User", foreign_keys=[actor_id])
