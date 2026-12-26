from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, Range
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import SLOT, Record


class PlanningRun(Record, Base):
    __tablename__ = "planning_runs"
    __table_args__ = (
        sa.CheckConstraint(
            "jsonb_typeof(settings)='object'", name="ck_planning_runs_settings"
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'ranked', 'optimal', 'feasible', 'infeasible', 'timed_out', 'failed')",
            name="ck_planning_runs_status",
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "requested_by"],
            ["dispatch.company_members.company_id", "dispatch.company_members.user_id"],
        ),
        sa.Index("planning_runs_i1", "company_id", "status", "created_at"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    requested_by: Mapped[UUID] = mapped_column()
    window_: Mapped[Range[datetime]] = mapped_column(SLOT)
    input_version: Mapped[str] = mapped_column(sa.Text)
    settings: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(sa.Text)

    company = relationship("Company", foreign_keys=[company_id])
    requested_by_member = relationship(
        "CompanyMember",
        foreign_keys="[PlanningRun.company_id, PlanningRun.requested_by]",
        viewonly=True,
    )
    recommendations = relationship(
        "AIRecommendation",
        foreign_keys="[AIRecommendation.company_id,AIRecommendation.run_id]",
        viewonly=True,
    )
