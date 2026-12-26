from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import MONEY_PKR, Record


class AIRecommendation(Record, Base):
    __tablename__ = "ai_recommendations"
    __table_args__ = (
        sa.CheckConstraint(
            "score BETWEEN 0 AND 100", name="ck_ai_recommendations_score"
        ),
        sa.CheckConstraint(
            "jsonb_typeof(evidence)='object'", name="ck_ai_recommendations_evidence"
        ),
        sa.CheckConstraint(
            "status IN ('candidate', 'recommended', 'excluded', 'unassigned')",
            name="ck_ai_recommendations_status",
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "run_id"],
            ["dispatch.planning_runs.company_id", "dispatch.planning_runs.id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "trip_id"],
            ["dispatch.trips.company_id", "dispatch.trips.id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "vehicle_id"],
            ["dispatch.vehicles.company_id", "dispatch.vehicles.id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "driver_id"],
            ["dispatch.drivers.company_id", "dispatch.drivers.id"],
        ),
        sa.CheckConstraint(
            "status NOT IN ('candidate','recommended') OR num_nulls(vehicle_id,driver_id,score)=0",
            name="ck_ai_recommendations_rule",
        ),
        sa.Index(
            "ai_recommendations_i1",
            "company_id",
            "run_id",
            "trip_id",
            unique=True,
            postgresql_where=sa.text("status='recommended'"),
        ),
        sa.Index("ai_recommendations_i2", "company_id", "run_id", "trip_id", "score"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    run_id: Mapped[UUID] = mapped_column()
    trip_id: Mapped[UUID] = mapped_column()
    vehicle_id: Mapped[UUID | None] = mapped_column()
    driver_id: Mapped[UUID | None] = mapped_column()
    score: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 3))
    estimated_revenue_pkr: Mapped[Decimal | None] = mapped_column(MONEY_PKR)
    estimated_cost_pkr: Mapped[Decimal | None] = mapped_column(MONEY_PKR)
    evidence: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(sa.Text)

    company = relationship("Company", foreign_keys=[company_id])
    run = relationship(
        "PlanningRun",
        foreign_keys="[AIRecommendation.company_id, AIRecommendation.run_id]",
        viewonly=True,
    )
    trip = relationship(
        "Trip",
        foreign_keys="[AIRecommendation.company_id, AIRecommendation.trip_id]",
        viewonly=True,
    )
    vehicle = relationship(
        "Vehicle",
        foreign_keys="[AIRecommendation.company_id, AIRecommendation.vehicle_id]",
        viewonly=True,
    )
    driver = relationship(
        "Driver",
        foreign_keys="[AIRecommendation.company_id, AIRecommendation.driver_id]",
        viewonly=True,
    )
