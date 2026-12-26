"""Add the marketplace, fleet, planning and supporting records."""

from pathlib import Path

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"
TABLES = [
    "users",
    "user_roles",
    "sessions",
    "companies",
    "company_members",
    "carriers",
    "locations",
    "personal_vehicles",
    "vehicles",
    "drivers",
    "vehicle_documents",
    "driver_documents",
    "resource_blocks",
    "loads",
    "load_images",
    "offers",
    "bookings",
    "booking_events",
    "personal_services",
    "reviews",
    "internal_jobs",
    "trips",
    "assignments",
    "trip_events",
    "expenses",
    "planning_runs",
    "ai_recommendations",
    "outbox_events",
    "notifications",
    "audit_logs",
    "idempotency_keys",
]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA public")
    op.execute("SET LOCAL search_path = dispatch, pg_catalog, public")
    op.execute("""CREATE DOMAIN money_pkr AS numeric(16,2)
  CHECK (VALUE >= 0 AND VALUE < 'Infinity');
CREATE DOMAIN slot AS tstzrange CHECK (
  NOT isempty(VALUE) AND lower_inc(VALUE) AND NOT upper_inc(VALUE)
  AND NOT lower_inf(VALUE) AND NOT upper_inf(VALUE)
  AND isfinite(lower(VALUE)) AND isfinite(upper(VALUE))
);""")
    # These frozen files belong to this revision, independent of future ORM edits.
    for name in ("0002_tables.sql", "0002_policies.sql"):
        op.execute((SQL_DIR / name).read_text(encoding="utf-8").strip())


def downgrade() -> None:
    # Guard against data loss and concurrent inserts, including offline scripts.
    qualified = ", ".join("dispatch." + table for table in TABLES)
    op.execute(f"LOCK TABLE {qualified} IN ACCESS EXCLUSIVE MODE")
    for table in TABLES:
        op.execute(f"""
            DO $guard$
            BEGIN
                IF EXISTS (SELECT FROM dispatch.{table}) THEN
                    RAISE EXCEPTION 'Refusing to drop populated dispatch.{table}';
                END IF;
            END
            $guard$
        """)
    op.execute("DROP TRIGGER record_change ON dispatch.vehicle_categories")
    op.execute(f"DROP TABLE {qualified}")
    for function in (
        "check_notice()",
        "staff(boolean)",
        "active_principals()",
        "actor()",
        "workspace()",
        "touch_record()",
    ):
        op.execute(f"DROP FUNCTION dispatch.{function}")
    op.execute("DROP DOMAIN dispatch.slot, dispatch.money_pkr")
    # Leave the shared btree_gist extension installed.
