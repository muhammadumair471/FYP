from collections.abc import Iterator
from functools import lru_cache

from pydantic import SecretStr
from sqlalchemy import Engine, URL, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def postgres_url(value: SecretStr | None) -> URL:
    if not value:
        raise RuntimeError("PostgreSQL connection URL is not configured")
    try:
        url = make_url(value.get_secret_value())
    except (ArgumentError, ValueError):
        raise ValueError("Invalid PostgreSQL connection URL") from None
    if url.drivername not in {"postgresql", "postgresql+psycopg"} or not url.database:
        raise ValueError("Use a PostgreSQL URL with an explicit database name")
    return url.set(drivername="postgresql+psycopg")


@lru_cache(maxsize=1)
def get_engine(value: SecretStr | None) -> Engine:
    return create_engine(
        postgres_url(value),
        pool_pre_ping=True,
        pool_timeout=5,
        connect_args={"connect_timeout": 5},
        hide_parameters=True,
    )


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(settings.database_url), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """One session per request. Write handlers must use an explicit transaction."""
    factory = get_session_factory()
    with factory() as session:
        yield session


def check_database(value: SecretStr | None) -> bool:
    with get_engine(value).connect() as connection:
        return connection.scalar(text("SELECT 1")) == 1
