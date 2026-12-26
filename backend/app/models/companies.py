from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class Company(Record, Base):
    __tablename__ = "companies"
    __table_args__ = (
        sa.CheckConstraint("btrim(name) <> ''", name="ck_companies_name"),
        sa.CheckConstraint(
            "verification_status IN ('pending','verified','rejected')",
            name="ck_companies_verification",
        ),
        sa.CheckConstraint(
            "cardinality(operating_areas) <= 50", name="ck_companies_areas"
        ),
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'retired')", name="ck_companies_status"
        ),
        sa.Index("companies_i1", "created_by"),
    )

    name: Mapped[str] = mapped_column(sa.Text)
    contact_email: Mapped[str | None] = mapped_column(sa.String(254))
    contact_phone: Mapped[str | None] = mapped_column(sa.String(30))
    address: Mapped[str | None] = mapped_column(sa.String(300))
    operating_areas: Mapped[list[str]] = mapped_column(
        ARRAY(sa.String(100)), server_default=sa.text("'{}'")
    )
    verification_status: Mapped[str] = mapped_column(
        sa.Text, server_default=sa.text("'pending'")
    )
    created_by: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    status: Mapped[str] = mapped_column(sa.Text)
    deleted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    created_by_user = relationship("User", foreign_keys=[created_by])
    members = relationship(
        "CompanyMember", foreign_keys="[CompanyMember.company_id]", viewonly=True
    )
    vehicles = relationship(
        "Vehicle", foreign_keys="[Vehicle.company_id]", viewonly=True
    )
    drivers = relationship("Driver", foreign_keys="[Driver.company_id]", viewonly=True)
    trips = relationship("Trip", foreign_keys="[Trip.company_id]", viewonly=True)
