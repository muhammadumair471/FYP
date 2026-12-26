from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class IdempotencyKey(Record, Base):
    __tablename__ = "idempotency_keys"
    __table_args__ = (
        sa.UniqueConstraint(
            "actor_id",
            "company_id",
            "operation",
            "retry_key",
            postgresql_nulls_not_distinct=True,
        ),
        sa.Index("idempotency_keys_i1", "expires_at"),
    )

    company_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.companies.id")
    )
    actor_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    operation: Mapped[str] = mapped_column(sa.Text)
    retry_key: Mapped[UUID] = mapped_column()
    request_digest: Mapped[str] = mapped_column(sa.Text)
    response: Mapped[dict | None] = mapped_column(JSONB)
    result_id: Mapped[UUID | None] = mapped_column()
    expires_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))

    company = relationship("Company", foreign_keys=[company_id])
    actor = relationship("User", foreign_keys=[actor_id])
