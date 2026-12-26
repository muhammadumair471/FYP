"""Grant scoped reads only to the configured non-owner application login."""

from sqlalchemy import text

from app.core.config import settings
from app.database.session import postgres_url
from scripts.database import owner_engine


def main() -> None:
    runtime = postgres_url(settings.database_url)
    engine = owner_engine()
    if not runtime.username or (runtime.host, runtime.port, runtime.database) != (
        engine.url.host,
        engine.url.port,
        engine.url.database,
    ):
        raise RuntimeError("Use separate logins on the same server and database")
    with engine.begin() as conn:
        safe = conn.scalar(
            text("""
            SELECT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls
                AND NOT rolcreaterole AND NOT pg_has_role(oid, current_user, 'MEMBER')
            FROM pg_roles WHERE rolname = :role
        """),
            {"role": runtime.username},
        )
        if not safe:
            raise RuntimeError("Require a restricted login independent of the owner")
        role = engine.dialect.identifier_preparer.quote(runtime.username)
        conn.exec_driver_sql(f"GRANT USAGE ON SCHEMA dispatch TO {role}")
        conn.exec_driver_sql(f"""
            GRANT SELECT ON dispatch.locations, dispatch.vehicle_categories,
                dispatch.company_members, dispatch.vehicles, dispatch.drivers,
                dispatch.trips, dispatch.assignments, dispatch.expenses,
                dispatch.resource_blocks, dispatch.trip_events, dispatch.internal_jobs,
                dispatch.planning_runs, dispatch.ai_recommendations, dispatch.notifications
            TO {role}
        """)
    print("Granted catalog and tenant-scoped reads. No application writes granted.")


if __name__ == "__main__":
    main()
