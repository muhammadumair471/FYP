"""Private cost revisions and company-scoped receipt deduplication."""

from pathlib import Path

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        (Path(__file__).parents[1] / "sql" / "0010_expenses.sql").read_text(
            encoding="utf8"
        )
    )


def downgrade():
    op.execute("""
    LOCK TABLE dispatch.expenses IN ACCESS EXCLUSIVE MODE;
    DO $$ BEGIN
      IF EXISTS(SELECT FROM dispatch.expenses WHERE notes IS NOT NULL OR receipt IS NOT NULL
        OR correction_reason IS NOT NULL OR superseded_status IS NOT NULL OR kind='lodging')
      THEN RAISE EXCEPTION 'Refusing to discard expense history'; END IF;
    END $$;
    DROP FUNCTION dispatch_auth.cost_command,dispatch_auth.visible_costs,dispatch_auth.trip_revenues;
    DROP INDEX dispatch.uq_active_receipt;
    ALTER TABLE dispatch.expenses DROP COLUMN receipt,DROP COLUMN notes,DROP COLUMN correction_reason,
      DROP COLUMN superseded_status, DROP CONSTRAINT ck_expenses_kind,
      ADD CONSTRAINT ck_expenses_kind CHECK(kind IN ('fuel','driver','tolls','maintenance','handling','empty_return','other'));
    """)
