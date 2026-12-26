from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class AuditLog(Record, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        sa.CheckConstraint(
            "result IN ('success', 'denied', 'failed')", name="ck_audit_logs_result"
        ),
        sa.Index("audit_logs_i1", "company_id", "created_at"),
        sa.Index("audit_logs_i2", "request_id"),
    )

    company_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.companies.id")
    )
    actor_id: Mapped[UUID | None] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    request_id: Mapped[UUID] = mapped_column()
    action: Mapped[str] = mapped_column(sa.Text)
    target_type: Mapped[str] = mapped_column(sa.Text)
    target_id: Mapped[UUID] = mapped_column()
    result: Mapped[str] = mapped_column(sa.Text)
    reason: Mapped[str | None] = mapped_column(sa.Text)

    company = relationship("Company", foreign_keys=[company_id])
    actor = relationship("User", foreign_keys=[actor_id])
