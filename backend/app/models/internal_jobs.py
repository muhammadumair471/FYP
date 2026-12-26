from datetime import date
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import MONEY_PKR, Record


class InternalJob(Record, Base):
    __tablename__ = "internal_jobs"
    __table_args__ = (
        sa.CheckConstraint(
            "weight_kg > 0 AND weight_kg < 'Infinity'",
            name="ck_internal_jobs_weight_kg",
        ),
        sa.CheckConstraint(
            "status IN ('open', 'planned', 'completed', 'cancelled')",
            name="ck_internal_jobs_status",
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.CheckConstraint("pickup_id <> destination_id", name="ck_internal_jobs_rule"),
        sa.Index("internal_jobs_i1", "company_id", "status", "pickup_date"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    pickup_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.locations.id"))
    destination_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.locations.id"))
    category_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("dispatch.vehicle_categories.id")
    )
    weight_kg: Mapped[Decimal] = mapped_column(sa.Numeric(12, 3))
    goods_type: Mapped[str] = mapped_column(sa.Text)
    pickup_date: Mapped[date] = mapped_column(sa.Date)
    revenue_pkr: Mapped[Decimal | None] = mapped_column(MONEY_PKR)
    status: Mapped[str] = mapped_column(sa.Text)

    company = relationship("Company", foreign_keys=[company_id])
    pickup = relationship("Location", foreign_keys=[pickup_id])
    destination = relationship("Location", foreign_keys=[destination_id])
    category = relationship("VehicleCategory", foreign_keys=[category_id])
