"""Company and carrier scoped return freight snapshot."""

from pathlib import Path

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade():
    sql = Path(__file__).resolve().parents[1] / "sql" / "0013_returns.sql"
    op.execute(sql.read_text(encoding="utf8"))


def downgrade():
    op.execute("DROP FUNCTION dispatch_auth.return_snapshot(uuid,timestamptz,numeric)")
