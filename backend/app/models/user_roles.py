from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class UserRole(Record, Base):
    __tablename__ = "user_roles"
    __table_args__ = (
        sa.CheckConstraint(
            "role IN ('customer', 'transporter', 'admin')", name="ck_user_roles_role"
        ),
        sa.Index(
            "user_roles_i1",
            "user_id",
            "role",
            unique=True,
            postgresql_where=sa.text("revoked_at IS NULL"),
        ),
    )

    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    role: Mapped[str] = mapped_column(sa.Text)
    granted_by: Mapped[UUID | None] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    revoked_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    user = relationship("User", foreign_keys=[user_id])
    granted_by_user = relationship("User", foreign_keys=[granted_by])
