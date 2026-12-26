"""In-app notification delivery and recipient-only reads."""

from pathlib import Path

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade():
    sql = Path(__file__).resolve().parents[1] / "sql" / "0014_notifications.sql"
    op.execute(sql.read_text(encoding="utf8"))


def downgrade():
    op.execute("""
        DROP TRIGGER notify_offer ON dispatch.offers;
        DROP TRIGGER notify_decision ON dispatch.offers;
        DROP TRIGGER notify_booking ON dispatch.outbox_events;
        DROP TRIGGER notify_trip ON dispatch.trip_events;
        DROP TRIGGER notify_pair ON dispatch.assignments;
        DROP TRIGGER notify_cancel ON dispatch.assignments;
        DROP TRIGGER notify_review ON dispatch.companies;
        DROP TRIGGER notify_review ON dispatch.vehicles;
        DROP TRIGGER notify_review ON dispatch.personal_vehicles;
        DROP TRIGGER notify_review ON dispatch.drivers;
        DROP FUNCTION dispatch.inbox_event();
        DROP FUNCTION dispatch.notify_users(uuid,uuid[],text,uuid,text,uuid);
        DROP FUNCTION dispatch_auth.my_notices(uuid),dispatch_auth.read_notice(uuid);
    """)
