"""Create the dispatch schema and shared vehicle category catalog."""

from alembic import op
import sqlalchemy as sa


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Fail on an existing schema rather than adopt an unrelated SQL baseline.
    op.execute(sa.schema.CreateSchema("dispatch"))
    op.execute("REVOKE ALL ON SCHEMA dispatch FROM PUBLIC")
    op.create_table(
        "vehicle_categories",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("btrim(label) <> ''", name="ck_category_label"),
        sa.CheckConstraint("status IN ('active', 'retired')", name="ck_category_status"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vehicle_categories")),
        sa.UniqueConstraint("label", name=op.f("uq_vehicle_categories_label")),
        schema="dispatch",
    )


def downgrade() -> None:
    # Lock and inspect in the same PostgreSQL transaction, including offline SQL.
    op.execute("LOCK TABLE dispatch.vehicle_categories IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $guard$
        BEGIN
            IF EXISTS (SELECT 1 FROM dispatch.vehicle_categories) THEN
                RAISE EXCEPTION 'Refusing to drop a populated category catalog';
            END IF;
        END
        $guard$;
    """)
    op.drop_table("vehicle_categories", schema="dispatch")
    op.execute(sa.schema.DropSchema("dispatch"))
