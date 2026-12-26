from datetime import date, datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class DriverDocument(Record, Base):
    __tablename__ = "driver_documents"
    __table_args__ = (
        sa.CheckConstraint("size_bytes > 0", name="ck_driver_documents_size_bytes"),
        sa.CheckConstraint(
            "status IN ('pending', 'ready', 'rejected', 'retired')",
            name="ck_driver_documents_status",
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "driver_id"],
            ["dispatch.drivers.company_id", "dispatch.drivers.id"],
        ),
        sa.Index("driver_documents_i1", "company_id", "driver_id", "status"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    driver_id: Mapped[UUID] = mapped_column()
    kind: Mapped[str] = mapped_column(sa.Text)
    content: Mapped[bytes | None] = mapped_column(sa.LargeBinary, deferred=True)
    object_key: Mapped[str] = mapped_column(sa.Text, unique=True)
    media_type: Mapped[str] = mapped_column(sa.Text)
    size_bytes: Mapped[int] = mapped_column(sa.BigInteger)
    expires_on: Mapped[date | None] = mapped_column(sa.Date)
    status: Mapped[str] = mapped_column(sa.Text)
    deleted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    company = relationship("Company", foreign_keys=[company_id])
    driver = relationship(
        "Driver",
        foreign_keys="[DriverDocument.company_id, DriverDocument.driver_id]",
        viewonly=True,
    )
