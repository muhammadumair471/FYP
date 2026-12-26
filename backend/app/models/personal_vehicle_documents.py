from datetime import date, datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.common import Record


class PersonalVehicleDocument(Record, Base):
    __tablename__ = "personal_vehicle_documents"
    __table_args__ = (
        sa.CheckConstraint(
            "size_bytes > 0", name="ck_personal_vehicle_documents_size_bytes"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'ready', 'rejected', 'retired')",
            name="ck_personal_vehicle_documents_status",
        ),
        sa.UniqueConstraint("user_id", "id"),
        sa.ForeignKeyConstraint(
            ["user_id", "vehicle_id"],
            ["dispatch.personal_vehicles.user_id", "dispatch.personal_vehicles.id"],
        ),
        sa.Index("personal_vehicle_documents_i1", "user_id", "vehicle_id", "status"),
    )

    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    vehicle_id: Mapped[UUID] = mapped_column()
    kind: Mapped[str] = mapped_column(sa.Text)
    content: Mapped[bytes | None] = mapped_column(sa.LargeBinary, deferred=True)
    object_key: Mapped[str] = mapped_column(sa.Text, unique=True)
    media_type: Mapped[str] = mapped_column(sa.Text)
    size_bytes: Mapped[int] = mapped_column(sa.BigInteger)
    expires_on: Mapped[date | None] = mapped_column(sa.Date)
    status: Mapped[str] = mapped_column(sa.Text)
    deleted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
