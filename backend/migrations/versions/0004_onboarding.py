"""Profile details and transactional company onboarding."""

from pathlib import Path

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        (Path(__file__).parents[1] / "sql" / "0004_onboarding.sql").read_text(
            encoding="utf-8"
        )
    )


def downgrade():
    op.execute("""
    LOCK TABLE dispatch.companies, dispatch.idempotency_keys IN ACCESS EXCLUSIVE MODE;
    DO $guard$ BEGIN
      IF EXISTS(SELECT FROM dispatch.companies WHERE contact_email IS NOT NULL OR contact_phone IS NOT NULL
        OR address IS NOT NULL OR cardinality(operating_areas)>0 OR verification_status<>'pending')
        OR EXISTS(SELECT FROM dispatch.idempotency_keys WHERE response IS NOT NULL)
      THEN RAISE EXCEPTION 'Refusing to drop populated onboarding fields'; END IF;
    END $guard$;
    """)
    for function in (
        "record_result",
        "previous_result",
        "change_member",
        "save_company",
        "roster",
        "team_guard",
        "my_invites",
        "my_companies",
        "edit_profile",
    ):
        op.execute(f"DROP FUNCTION dispatch_auth.{function}")
    op.execute("""
    ALTER TABLE dispatch.idempotency_keys DROP COLUMN response;
    ALTER TABLE dispatch.companies DROP COLUMN contact_email, DROP COLUMN contact_phone,
      DROP COLUMN address, DROP COLUMN operating_areas, DROP COLUMN verification_status;
    """)
