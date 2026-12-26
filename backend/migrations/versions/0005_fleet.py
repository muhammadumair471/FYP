"""Scoped fleet commands, private document storage and payload constraints."""

from pathlib import Path

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None
assets = ("vehicles", "personal_vehicles", "drivers")
documents = ("vehicle_documents", "driver_documents", "personal_vehicle_documents")


def upgrade():
    for table in assets:
        driver = table == "drivers"
        field = "license_number" if driver else "registration"
        status = "license_status" if driver else "verification_status"
        owner = "user_id" if table == "personal_vehicles" else "company_id"
        op.execute(f"""ALTER TABLE dispatch.{table} ADD COLUMN {status} text NOT NULL DEFAULT 'pending'
          CONSTRAINT ck_{table}_verification CHECK ({status} IN ('pending','verified','rejected'));
        CREATE UNIQUE INDEX {table}_normalized ON dispatch.{table}
          ({owner},upper(regexp_replace({field}, '[ -]', '', 'g'))) WHERE deleted_at IS NULL;""")
    op.execute(
        (Path(__file__).parents[1] / "sql" / "0005_fleet.sql").read_text(
            encoding="utf8"
        )
    )
    for table in assets + documents:
        predicate = (
            "user_id=dispatch.actor() AND dispatch_auth.personal_access()"
            if table.startswith("personal")
            else "company_id=dispatch.workspace() AND dispatch.staff(true)"
        )
        op.execute(
            f"CREATE POLICY fleet_write ON dispatch.{table} FOR ALL USING ({predicate}) WITH CHECK ({predicate})"
        )


def downgrade():
    for table in assets + documents:
        check = (
            "true"
            if table == "personal_vehicle_documents"
            else (
                "content IS NOT NULL"
                if table in documents
                else ("license_status" if table == "drivers" else "verification_status")
                + " <> 'pending'"
            )
        )
        op.execute(f"""LOCK TABLE dispatch.{table} IN ACCESS EXCLUSIVE MODE;
        DO $guard$ BEGIN IF EXISTS (SELECT FROM dispatch.{table} WHERE {check})
        THEN RAISE EXCEPTION 'Refusing to discard fleet data'; END IF; END $guard$;
        DROP POLICY fleet_write ON dispatch.{table};""")
    for table in (
        "vehicles",
        "personal_vehicles",
        "loads",
        "internal_jobs",
        "trips",
        "bookings",
    ):
        op.execute(f"DROP TRIGGER protect_payload ON dispatch.{table}")
    for table in ("assignments", "personal_services"):
        op.execute(f"DROP TRIGGER capacity_guard ON dispatch.{table}")
    op.execute("""DROP FUNCTION dispatch.protect_payload(), dispatch.capacity_guard(),
      dispatch_auth.personal_access(),dispatch_auth.driver_contact(uuid),dispatch_auth.retire_driver(uuid);
      DROP TABLE dispatch.personal_vehicle_documents;
      ALTER TABLE dispatch.vehicle_documents DROP COLUMN content;
      ALTER TABLE dispatch.driver_documents DROP COLUMN content;""")
    for table in assets:
        status = "license_status" if table == "drivers" else "verification_status"
        op.execute(
            f"DROP INDEX dispatch.{table}_normalized; ALTER TABLE dispatch.{table} DROP COLUMN {status}"
        )
