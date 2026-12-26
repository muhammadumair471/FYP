"""Read-only matching projection with scoped booking and driver checks."""

from pathlib import Path

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade():
    sql = Path(__file__).resolve().parents[1] / "sql" / "0012_matching.sql"
    op.execute(sql.read_text(encoding="utf8"))


def downgrade():
    op.execute("DROP FUNCTION dispatch_auth.match_snapshot(uuid)")
