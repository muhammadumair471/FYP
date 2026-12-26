"""Administrative review snapshots, separate from customer ratings."""

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.common import Record


class ReviewCase(Record, Base):
    __tablename__ = "review_cases"
    __table_args__ = (
        sa.CheckConstraint(
            "queue IN ('verifications','documents','reports')", name="ck_review_queue"
        ),
        sa.CheckConstraint(
            "status IN ('pending','approved','rejected')", name="ck_review_status"
        ),
        sa.CheckConstraint(
            "(status='pending')=(decision_reason IS NULL)", name="ck_review_decision"
        ),
        sa.Index("review_queue_idx", "queue", "status", "created_at", "id"),
        sa.Index(
            "review_pending_subject",
            "subject_type",
            "subject_id",
            unique=True,
            postgresql_where=sa.text("queue='verifications' AND status='pending'"),
        ),
    )
    queue: Mapped[str] = mapped_column(sa.Text)
    subject_type: Mapped[str] = mapped_column(sa.Text)
    subject_id: Mapped[UUID]
    company_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.companies.id")
    )
    applicant: Mapped[UUID | None] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    display_name: Mapped[str] = mapped_column(sa.Text)
    statement: Mapped[str] = mapped_column(sa.Text)
    status: Mapped[str] = mapped_column(sa.Text, server_default="pending")
    decision_reason: Mapped[str | None] = mapped_column(sa.Text)
