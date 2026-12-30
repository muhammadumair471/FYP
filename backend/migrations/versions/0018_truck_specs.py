"""Store private truck body and cargo length without guessing legacy values."""

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

tables = ("vehicles", "personal_vehicles")


def upgrade():
    for table in tables:
        op.add_column(table, sa.Column("body_type", sa.String(60)), schema="dispatch")
        op.add_column(
            table, sa.Column("cargo_length_ft", sa.Numeric(5, 2)), schema="dispatch"
        )
        op.create_check_constraint(
            f"ck_{table}_body_type",
            table,
            "btrim(body_type) <> '' AND body_type !~ '[[:cntrl:]]'",
            schema="dispatch",
        )
        op.create_check_constraint(
            f"ck_{table}_cargo_length",
            table,
            "cargo_length_ft > 0 AND cargo_length_ft < 1000",
            schema="dispatch",
        )


def downgrade():
    for table in tables:
        op.drop_column(table, "cargo_length_ft", schema="dispatch")
        op.drop_column(table, "body_type", schema="dispatch")
