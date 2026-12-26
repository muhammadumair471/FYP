from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class LoadImage(Record, Base):
    __tablename__ = "load_images"
    __table_args__ = (
        sa.CheckConstraint("position BETWEEN 1 AND 5", name="ck_load_images_position"),
        sa.CheckConstraint(
            "mime_type IN ('image/jpeg','image/png')", name="ck_load_images_mime_type"
        ),
        sa.CheckConstraint(
            "size_bytes BETWEEN 1 AND 5000000", name="ck_load_images_size_bytes"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'ready', 'failed')", name="ck_load_images_status"
        ),
        sa.UniqueConstraint("load_id", "position"),
    )

    load_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.loads.id"))
    position: Mapped[int] = mapped_column(sa.SmallInteger)
    content: Mapped[bytes | None] = mapped_column(sa.LargeBinary, deferred=True)
    object_key: Mapped[str] = mapped_column(sa.Text, unique=True)
    mime_type: Mapped[str] = mapped_column(sa.Text)
    size_bytes: Mapped[int] = mapped_column()
    status: Mapped[str] = mapped_column(sa.Text)

    load = relationship("Load", foreign_keys=[load_id])
