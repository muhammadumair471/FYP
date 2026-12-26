"""Compose entrypoint. Build DSNs only inside the process that needs them."""

import os
import sys
from pathlib import Path

from sqlalchemy import URL


def secret(name: str) -> str:
    value = (Path("/run/secrets") / name).read_text(encoding="utf8").rstrip("\r\n")
    if len(value) < 32 or value.startswith("<") or "\n" in value or "\r" in value:
        raise RuntimeError(f"Missing or invalid {name}")
    return value


def dsn(user: str, password: str | None = None) -> str:
    return URL.create(
        "postgresql+psycopg",
        username=user,
        password=password,
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        database=os.environ["DB_NAME"],
    ).render_as_string(hide_password=False)


def main(command: str) -> None:
    if command == "serve":
        os.environ["DATABASE_URL"] = dsn("dispatch_app", secret("runtime_password"))
        os.environ["JWT_SECRET"] = secret("jwt_secret")
        os.execv(
            sys.executable,
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "0.0.0.0",
                "--port",
                "8000",
                "--no-access-log",
                "--no-proxy-headers",
            ],
        )
    elif command in {"migrate", "current", "check", "cities"}:
        os.environ["MIGRATION_DATABASE_URL"] = dsn(
            "dispatch_owner", secret("owner_password")
        )
        # grant_runtime uses the name and target only. Never mount the API password here.
        os.environ["DATABASE_URL"] = dsn("dispatch_app")
        if command == "cities":
            from scripts.database import owner_engine
            from scripts.routing_cities import populate

            with owner_engine().begin() as db:
                populate(db)
            return
        from alembic import command as alembic
        from alembic.config import Config

        config = Config("alembic.ini")
        if command == "migrate":
            from scripts.grant_runtime import main as grant

            alembic.upgrade(config, "head")
            grant()
        elif command == "current":
            alembic.current(config, verbose=True)
        else:
            alembic.check(config)
    else:
        raise SystemExit("Use serve, migrate, current, check or cities")


if __name__ == "__main__":
    main(sys.argv[1])
