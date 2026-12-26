from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class Driver(Record, Base):
    __tablename__ = "drivers"
    __table_args__ = (
        sa.CheckConstraint(
            "license_status IN ('pending','verified','rejected')",
            name="ck_drivers_verification",
        ),
        sa.Index(
            "drivers_normalized",
            "company_id",
            sa.text("upper(regexp_replace(license_number, '[ -]', '', 'g'))"),
            unique=True,
            postgresql_where=sa.text("deleted_at IS NULL"),
        ),
        sa.CheckConstraint(
            "status IN ('available', 'off_duty', 'suspended', 'retired')",
            name="ck_drivers_status",
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "user_id"],
            ["dispatch.company_members.company_id", "dispatch.company_members.user_id"],
        ),
        sa.UniqueConstraint("company_id", "user_id"),
        sa.Index(
            "drivers_i1",
            "company_id",
            "license_number",
            unique=True,
            postgresql_where=sa.text("deleted_at IS NULL"),
        ),
        sa.Index("drivers_i2", "company_id", "status"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    user_id: Mapped[UUID] = mapped_column()
    license_number: Mapped[str] = mapped_column(sa.Text)
    license_status: Mapped[str] = mapped_column(
        sa.Text, server_default=sa.text("'pending'")
    )
    status: Mapped[str] = mapped_column(sa.Text)
    deleted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    company = relationship("Company", foreign_keys=[company_id])
    membership = relationship(
        "CompanyMember",
        foreign_keys="[Driver.company_id, Driver.user_id]",
        viewonly=True,
    )
    documents = relationship(
        "DriverDocument",
        foreign_keys="[DriverDocument.company_id,DriverDocument.driver_id]",
        viewonly=True,
    )
