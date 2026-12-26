"""Transporter quotes and scoped comparisons."""

from pathlib import Path

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        (Path(__file__).parents[1] / "sql" / "0007_offers.sql").read_text(
            encoding="utf8"
        )
    )


def downgrade():
    op.execute("""
    LOCK TABLE dispatch.offers IN ACCESS EXCLUSIVE MODE;
    DO $guard$ BEGIN
     IF EXISTS(SELECT FROM dispatch.offers WHERE estimated_pickup IS NOT NULL OR estimated_delivery IS NOT NULL)
     THEN RAISE EXCEPTION 'Refusing to discard offer estimates'; END IF;
    END $guard$;
    DROP FUNCTION dispatch_auth.write_offer, dispatch_auth.quotes;
    DROP INDEX dispatch.offers_compare;
    ALTER TABLE dispatch.offers DROP COLUMN estimated_pickup, DROP COLUMN estimated_delivery, DROP COLUMN currency;
    """)
