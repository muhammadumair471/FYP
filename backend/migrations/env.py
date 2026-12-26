"""Run migrations only for the Dispatch AI schema."""
from pathlib import Path

from alembic import context
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, pool

import app.models  # Register mappings before examining Base.metadata.
from app.database.base import Base
from app.database.session import postgres_url


class MigrationSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env.migrations",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )
    migration_database_url: SecretStr


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name == Base.metadata.schema
    return True


options = dict(
    target_metadata=Base.metadata,
    include_schemas=True,
    include_name=include_name,
    compare_type=True,
    version_table_schema="public",
)

if context.is_offline_mode():
    context.configure(dialect_name="postgresql", literal_binds=True, **options)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(
        postgres_url(MigrationSettings().migration_database_url),
        poolclass=pool.NullPool,
        connect_args={"connect_timeout": 5},
        hide_parameters=True,
    )
    with engine.connect() as connection:
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()
