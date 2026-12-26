"""Migration credentials are available only to administrative commands."""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

from app.database.session import postgres_url


class MigrationSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env.migrations",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )
    migration_database_url: SecretStr


def owner_engine() -> Engine:
    return create_engine(
        postgres_url(MigrationSettings().migration_database_url),
        poolclass=NullPool,
        connect_args={"connect_timeout": 5},
        hide_parameters=True,
    )
