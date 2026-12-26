from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import SLOT, Record


class ResourceBlock(Record, Base):
    __tablename__ = "resource_blocks"
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('active', 'cancelled')", name="ck_resource_blocks_status"
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["dispatch.vehicles.company_id", "dispatch.vehicles.id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "driver_id"],
            ["dispatch.drivers.company_id", "dispatch.drivers.id"],
        ),
        sa.CheckConstraint(
            "num_nonnulls(vehicle_id,driver_id)=1", name="ck_resource_blocks_rule"
        ),
        sa.Index("resource_blocks_i1", "company_id", "vehicle_id", "status"),
        sa.Index("resource_blocks_i2", "company_id", "driver_id", "status"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    vehicle_id: Mapped[UUID | None] = mapped_column()
    driver_id: Mapped[UUID | None] = mapped_column()
    window_: Mapped[Range[datetime]] = mapped_column(SLOT)
    reason: Mapped[str] = mapped_column(sa.Text)
    status: Mapped[str] = mapped_column(sa.Text)

    company = relationship("Company", foreign_keys=[company_id])
    vehicle = relationship(
        "Vehicle",
        foreign_keys="[ResourceBlock.company_id, ResourceBlock.vehicle_id]",
        viewonly=True,
    )
    driver = relationship(
        "Driver",
        foreign_keys="[ResourceBlock.company_id, ResourceBlock.driver_id]",
        viewonly=True,
    )
