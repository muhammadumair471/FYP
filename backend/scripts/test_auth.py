"""Create one disposable local database and run the full PostgreSQL HTTP suite."""

import os
import secrets
import subprocess
import sys
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg import sql

from app.core.config import settings
from app.database.session import postgres_url
from scripts.database import MigrationSettings


def main(*, live_routes=False, live_market=False):
    app = postgres_url(settings.database_url)
    owner = postgres_url(MigrationSettings().migration_database_url)
    if (
        app.host != "127.0.0.1"
        or (app.host, app.port) != (owner.host, owner.port)
        or app.query
        or owner.query
    ):
        raise RuntimeError("This helper requires the local development cluster")
    password = os.getenv("DISPATCH_TEST_ADMIN_PASSWORD") or dotenv_values(
        Path(os.environ["LOCALAPPDATA"]) / "DispatchAI" / "admin.env"
    ).get("PGPASSWORD")
    if not password:
        raise RuntimeError("Missing local postgres test credentials")
    name = "dispatch_scratch_" + secrets.token_hex(10)
    env = {
        **os.environ,
        "DISPATCH_AUTH_TEST": "1",
        # Never send synthetic test data to the development routing provider.
        "OSRM_BASE_URL": str(settings.osrm_base_url or "") if live_routes else "",
        "DISPATCH_TEST_SEEDED": "1",
        "MIGRATION_DATABASE_URL": owner.set(database=name).render_as_string(
            hide_password=False
        ),
        "DATABASE_URL": app.set(database=name).render_as_string(hide_password=False),
        "JWT_SECRET": secrets.token_urlsafe(48),
    }
    env.pop("DISPATCH_TEST_ADMIN_PASSWORD", None)

    def run(*args):
        subprocess.run([sys.executable, "-m", *args], env=env, check=True)

    with psycopg.connect(
        host=app.host,
        port=app.port or 5432,
        user="postgres",
        dbname="postgres",
        password=password,
        autocommit=True,
    ) as conn:
        conn.execute(
            sql.SQL("CREATE DATABASE {} OWNER {}").format(
                sql.Identifier(name), sql.Identifier(owner.username)
            )
        )
        try:
            run("alembic", "upgrade", "head")
            run("alembic", "check")
            run("scripts.grant_runtime")
            run("scripts.seed_demo", "--fictional")
            if live_market:
                env["CORS_ORIGINS"] = '["http://127.0.0.1:15173"]'
                run("scripts.browser_market")
            elif live_routes:
                run("scripts.routing_cities")
                run("unittest", "discover", "-s", "tests", "-p", "live_routes.py", "-v")
            else:
                run("unittest", "discover", "-s", "tests", "-v")
        finally:
            conn.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--live-market",
        action="store_true",
        help="Register two accounts and book a fictional load through Edge and PostgreSQL",
    )
    mode.add_argument(
        "--live-routes",
        action="store_true",
        help="Run the optional online Edge routing check instead of the offline suite",
    )
    main(**vars(parser.parse_args()))
