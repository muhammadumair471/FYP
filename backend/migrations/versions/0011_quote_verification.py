"""Expose only the bidding company's verification state to the load owner."""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE FUNCTION dispatch_auth.quote_verification(oid uuid) RETURNS text
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
      SELECT f.verification_status FROM dispatch.offers o
      JOIN dispatch.loads l ON l.id=o.load_id
      JOIN dispatch.carriers c ON c.id=o.carrier_id
      JOIN dispatch.companies f ON f.id=c.company_id
      WHERE o.id=oid AND l.customer_id=dispatch.actor() AND dispatch_auth.load_customer()
    $$;
    REVOKE EXECUTE ON FUNCTION dispatch_auth.quote_verification(uuid) FROM PUBLIC;
    """)


def downgrade():
    op.execute("DROP FUNCTION dispatch_auth.quote_verification(uuid)")
