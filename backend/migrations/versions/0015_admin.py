"""Moderation cases, protected projections and atomic review decisions."""

from pathlib import Path

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "review_cases",
        sa.Column(
            "id", UUID, primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("company_id", UUID, sa.ForeignKey("dispatch.companies.id")),
        sa.Column("applicant", UUID, sa.ForeignKey("dispatch.users.id")),
        sa.Column("subject_id", UUID, nullable=False),
        *(
            sa.Column(name, sa.Text, nullable=False)
            for name in ("queue", "subject_type", "display_name", "statement")
        ),
        sa.Column("status", sa.Text, nullable=False, server_default="pending"),
        sa.Column("decision_reason", sa.Text),
        sa.CheckConstraint(
            "queue IN ('verifications','documents','reports')", name="ck_review_queue"
        ),
        sa.CheckConstraint(
            "status IN ('pending','approved','rejected')", name="ck_review_status"
        ),
        sa.CheckConstraint(
            "(status='pending')=(decision_reason IS NULL)", name="ck_review_decision"
        ),
        schema="dispatch",
    )
    op.create_index(
        "review_queue_idx",
        "review_cases",
        ["queue", "status", "created_at", "id"],
        schema="dispatch",
    )
    op.create_index(
        "review_pending_subject",
        "review_cases",
        ["subject_type", "subject_id"],
        unique=True,
        schema="dispatch",
        postgresql_where=sa.text("queue='verifications' AND status='pending'"),
    )
    op.execute(
        (Path(__file__).resolve().parents[1] / "sql" / "0015_admin.sql").read_text(
            encoding="utf8"
        )
    )


def downgrade():
    op.execute("""
    DO $$ BEGIN IF EXISTS(SELECT FROM dispatch.review_cases)
    THEN RAISE EXCEPTION 'Preserve review history before downgrade'; END IF; END $$;
    DROP FUNCTION dispatch_auth.admin_decide,dispatch_auth.submit_case,dispatch_auth.review_rows,dispatch_auth.open_listings,dispatch_auth.admin_history;
    DROP FUNCTION dispatch.is_reviewer;
    DROP VIEW dispatch.review_documents;
    """)
    op.drop_table("review_cases", schema="dispatch")
