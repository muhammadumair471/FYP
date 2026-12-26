"""Expose narrowly scoped account commands to the API login."""

from pathlib import Path

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        (Path(__file__).parents[1] / "sql" / "0003_auth.sql").read_text(
            encoding="utf-8"
        )
    )


def downgrade():
    for name in (
        "memberships",
        "principal",
        "rotate",
        "start_session",
        "credentials",
        "register_account",
        "activate",
    ):
        op.execute(f"DROP FUNCTION dispatch_auth.{name}")
    op.execute("DROP SCHEMA dispatch_auth")
