"""Atomic acceptance, offline arrangements and shared booking events."""

from pathlib import Path

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def event_checks(include_confirmation: bool):
    progress = "'scheduled','picked_up','in_transit','delayed','delivered'"
    if include_confirmation:
        progress = "'confirmed'," + progress
    op.execute(f"""
    ALTER TABLE dispatch.booking_events DROP CONSTRAINT ck_booking_events_event,
     DROP CONSTRAINT ck_booking_events_rule,
     ADD CONSTRAINT ck_booking_events_event CHECK(event IN ('proposed','agreed','rejected','requested','approved',{progress})),
     ADD CONSTRAINT ck_booking_events_rule CHECK(
       (track='arrangement' AND event IN ('proposed','agreed','rejected')) OR
       (track='cancellation' AND event IN ('requested','approved','rejected')) OR
       (track='progress' AND event IN ({progress})));
    """)


def upgrade():
    event_checks(True)
    op.execute(
        (Path(__file__).parents[1] / "sql" / "0008_bookings.sql").read_text(
            encoding="utf8"
        )
    )


def downgrade():
    op.execute("""
    LOCK TABLE dispatch.bookings, dispatch.booking_events IN ACCESS EXCLUSIVE MODE;
    DO $guard$ BEGIN
      IF EXISTS(SELECT FROM dispatch.booking_events WHERE event='confirmed')
      THEN RAISE EXCEPTION 'Refusing to discard booking confirmations'; END IF;
    END $guard$;
    DROP TRIGGER sync_booked_trip ON dispatch.trips;
    DROP FUNCTION dispatch.sync_booked_trip(), dispatch_auth.booking_action,
      dispatch_auth.accept_offer, dispatch_auth.party_history, dispatch_auth.party_bookings;
    ALTER TABLE dispatch.bookings DROP COLUMN payment_mode;
    """)
    event_checks(False)
