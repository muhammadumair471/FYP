from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class Carrier(Record, Base):
    __tablename__ = "carriers"
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'retired')", name="ck_carriers_status"
        ),
        sa.CheckConstraint(
            "num_nonnulls(user_id,company_id)=1", name="ck_carriers_rule"
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.UniqueConstraint("user_id", "id"),
    )

    user_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.users.id"), unique=True
    )
    company_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.companies.id"), unique=True
    )
    status: Mapped[str] = mapped_column(sa.Text)

    user = relationship("User", foreign_keys=[user_id])
    company = relationship("Company", foreign_keys=[company_id])
