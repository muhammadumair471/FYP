"""Scoped trip operations and driver access."""

from pathlib import Path

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def states(new):
    pickup = "'pickup_started'," if new else ""
    issue = "'issue_reported'," if new else ""
    op.execute(f"""
    ALTER TABLE dispatch.trips DROP CONSTRAINT ck_trips_status,
      ADD CONSTRAINT ck_trips_status CHECK(status IN ('planned','assigned','acknowledged',{pickup}'picked_up','in_transit','delivered','closed','cancelled'));
    ALTER TABLE dispatch.trip_events DROP CONSTRAINT ck_trip_events_event,
      ADD CONSTRAINT ck_trip_events_event CHECK(event IN ('planned','assigned','acknowledged',{pickup}{issue}'picked_up','in_transit','delay','delivered','closed','reopened','cancelled'));
    """)


def upgrade():
    states(True)
    op.execute("""ALTER TABLE dispatch.trip_events ADD COLUMN proof jsonb,
    ADD CONSTRAINT ck_trip_events_proof CHECK(proof IS NULL OR (event='delivered' AND jsonb_typeof(proof)='object'))""")
    op.execute(
        (Path(__file__).parents[1] / "sql" / "0009_trips.sql").read_text(
            encoding="utf8"
        )
    )


def downgrade():
    states(False)
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM dispatch.trip_events WHERE proof IS NOT NULL)
    THEN RAISE EXCEPTION 'Cannot discard delivery metadata'; END IF; END $$;
    DROP FUNCTION dispatch_auth.trip_command, dispatch_auth.my_trip, dispatch_auth.my_driving_work;
    ALTER TABLE dispatch.trip_events DROP COLUMN proof;""")
