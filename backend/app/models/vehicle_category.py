from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class VehicleCategory(Base):
    """Shared labels only. Registered capacity belongs to each vehicle."""

    __tablename__ = "vehicle_categories"
    __table_args__ = (
        CheckConstraint("btrim(label) <> ''", name="ck_category_label"),
        CheckConstraint("status IN ('active', 'retired')", name="ck_category_status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    label: Mapped[str] = mapped_column(Text, unique=True)
    status: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
