from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class OutboxEvent(Record, Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('pending', 'leased', 'delivered', 'failed')",
            name="ck_outbox_events_status",
        ),
        sa.CheckConstraint("attempts >= 0", name="ck_outbox_events_attempts"),
        sa.UniqueConstraint("company_id", "id"),
        sa.Index("outbox_events_i1", "status", "next_attempt_at"),
    )

    company_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.companies.id")
    )
    event_type: Mapped[str] = mapped_column(sa.Text)
    resource_id: Mapped[UUID] = mapped_column()
    status: Mapped[str] = mapped_column(sa.Text)
    attempts: Mapped[int] = mapped_column(server_default=sa.text("0"))
    next_attempt_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()")
    )
    lease_until: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    company = relationship("Company", foreign_keys=[company_id])
