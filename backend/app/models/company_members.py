from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class CompanyMember(Record, Base):
    __tablename__ = "company_members"
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('invited', 'active', 'revoked')",
            name="ck_company_members_status",
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.CheckConstraint(
            "is_owner OR is_dispatcher OR is_driver OR can_bid",
            name="ck_company_members_rule",
        ),
        sa.UniqueConstraint("company_id", "user_id"),
        sa.Index("company_members_i1", "user_id", "status"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    is_owner: Mapped[bool] = mapped_column(server_default=sa.text("false"))
    is_dispatcher: Mapped[bool] = mapped_column(server_default=sa.text("false"))
    is_driver: Mapped[bool] = mapped_column(server_default=sa.text("false"))
    can_bid: Mapped[bool] = mapped_column(server_default=sa.text("false"))
    status: Mapped[str] = mapped_column(sa.Text)

    company = relationship("Company", foreign_keys=[company_id])
    user = relationship("User", foreign_keys=[user_id])
