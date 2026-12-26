from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class Review(Record, Base):
    __tablename__ = "reviews"
    __table_args__ = (
        sa.CheckConstraint("side IN ('customer', 'carrier')", name="ck_reviews_side"),
        sa.CheckConstraint("stars BETWEEN 1 AND 5", name="ck_reviews_stars"),
        sa.CheckConstraint(
            "status IN ('pending', 'published', 'hidden')", name="ck_reviews_status"
        ),
        sa.UniqueConstraint("booking_id", "side"),
        sa.Index("reviews_i1", "author_id", "created_at"),
    )

    booking_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.bookings.id"))
    author_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    side: Mapped[str] = mapped_column(sa.Text)
    stars: Mapped[int] = mapped_column(sa.SmallInteger)
    comment: Mapped[str | None] = mapped_column(sa.Text)
    status: Mapped[str] = mapped_column(sa.Text)

    booking = relationship("Booking", foreign_keys=[booking_id])
    author = relationship("User", foreign_keys=[author_id])
