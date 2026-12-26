from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class UserSession(Record, Base):
    __tablename__ = "sessions"
    __table_args__ = (
        sa.CheckConstraint("expires_at > created_at", name="ck_sessions_rule"),
        sa.Index("sessions_i1", "user_id", "expires_at"),
    )

    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    refresh_digest: Mapped[str] = mapped_column(sa.Text, unique=True)
    expires_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    user = relationship("User", foreign_keys=[user_id])
