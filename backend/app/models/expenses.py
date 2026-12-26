from datetime import date
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import MONEY_PKR, Record


class Expense(Record, Base):
    __tablename__ = "expenses"
    __table_args__ = (
        sa.CheckConstraint(
            "kind IN ('fuel', 'driver', 'tolls', 'maintenance', 'handling', 'empty_return', 'lodging', 'other')",
            name="ck_expenses_kind",
        ),
        sa.CheckConstraint("amount_pkr > 0", name="ck_expenses_amount_pkr"),
        sa.CheckConstraint(
            "superseded_status IS NULL OR (status='superseded' AND superseded_status IN ('pending','approved','rejected'))",
            name="ck_expenses_history",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'superseded')",
            name="ck_expenses_status",
        ),
        sa.UniqueConstraint("company_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "trip_id"],
            ["dispatch.trips.company_id", "dispatch.trips.id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "submitted_by"],
            ["dispatch.company_members.company_id", "dispatch.company_members.user_id"],
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "decided_by"],
            ["dispatch.company_members.company_id", "dispatch.company_members.user_id"],
        ),
        sa.CheckConstraint(
            "status NOT IN ('approved','rejected') OR (decided_by IS NOT NULL AND decision_reason IS NOT NULL)",
            name="ck_expenses_rule",
        ),
        sa.UniqueConstraint("company_id", "trip_id", "id"),
        sa.ForeignKeyConstraint(
            ["company_id", "trip_id", "replaces_id"],
            [
                "dispatch.expenses.company_id",
                "dispatch.expenses.trip_id",
                "dispatch.expenses.id",
            ],
        ),
        sa.CheckConstraint("replaces_id <> id", name="ck_expenses_consistency"),
        sa.UniqueConstraint("company_id", "replaces_id"),
        sa.CheckConstraint(
            "receipt IS NULL OR (jsonb_typeof(receipt)='object' AND coalesce(receipt->>'sha256','') ~ '^[a-f0-9]{64}$')",
            name="ck_expenses_receipt",
        ),
        sa.Index(
            "uq_active_receipt",
            "company_id",
            sa.text("(receipt ->> 'sha256')"),
            unique=True,
            postgresql_where=sa.text(
                "receipt IS NOT NULL AND status IN ('pending','approved')"
            ),
        ),
        sa.Index("expenses_i1", "company_id", "trip_id", "status"),
        sa.Index("expenses_i2", "company_id", "incurred_on"),
    )

    company_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.companies.id"))
    trip_id: Mapped[UUID] = mapped_column()
    submitted_by: Mapped[UUID] = mapped_column()
    kind: Mapped[str] = mapped_column(sa.Text)
    amount_pkr: Mapped[Decimal] = mapped_column(MONEY_PKR)
    incurred_on: Mapped[date] = mapped_column(sa.Date)
    status: Mapped[str] = mapped_column(sa.Text)
    superseded_status: Mapped[str | None] = mapped_column(sa.Text)
    decided_by: Mapped[UUID | None] = mapped_column()
    notes: Mapped[str | None] = mapped_column(sa.Text)
    receipt: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    correction_reason: Mapped[str | None] = mapped_column(sa.Text)
    decision_reason: Mapped[str | None] = mapped_column(sa.Text)
    replaces_id: Mapped[UUID | None] = mapped_column()

    company = relationship("Company", foreign_keys=[company_id])
    trip = relationship(
        "Trip", foreign_keys="[Expense.company_id, Expense.trip_id]", viewonly=True
    )
    submitted_by_member = relationship(
        "CompanyMember",
        foreign_keys="[Expense.company_id, Expense.submitted_by]",
        viewonly=True,
    )
    decided_by_member = relationship(
        "CompanyMember",
        foreign_keys="[Expense.company_id, Expense.decided_by]",
        viewonly=True,
    )
    previous = relationship(
        "Expense",
        foreign_keys="[Expense.company_id, Expense.trip_id, Expense.replaces_id]",
        viewonly=True,
        remote_side="[Expense.company_id, Expense.trip_id, Expense.id]",
    )
