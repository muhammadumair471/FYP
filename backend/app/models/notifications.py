from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class Notification(Record, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["company_id", "user_id"],
            ["dispatch.company_members.company_id", "dispatch.company_members.user_id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "event_id"],
            ["dispatch.outbox_events.company_id", "dispatch.outbox_events.id"],
        ),
        sa.UniqueConstraint("event_id", "user_id"),
        sa.Index("notifications_i1", "user_id", "company_id", "created_at"),
    )

    company_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.companies.id")
    )
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    event_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.outbox_events.id"))
    message: Mapped[str] = mapped_column(sa.Text)
    read_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    company = relationship("Company", foreign_keys=[company_id])
    user = relationship("User", foreign_keys=[user_id])
    event = relationship("OutboxEvent", foreign_keys=[event_id])
    membership = relationship(
        "CompanyMember",
        foreign_keys="[Notification.company_id, Notification.user_id]",
        viewonly=True,
    )
