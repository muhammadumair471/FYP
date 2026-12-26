from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Initialize the engine only when a database-backed operation needs it."""
    if settings.database_url is None:
        raise RuntimeError("Set DATABASE_URL before using PostgreSQL")
    url = make_url(settings.database_url.get_secret_value())
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("DATABASE_URL must use PostgreSQL with psycopg")
    engine = create_engine(
        url.set(drivername="postgresql+psycopg"),
        pool_pre_ping=True,
        hide_parameters=True,
    )
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """One session per request. Write handlers must use an explicit transaction."""
    factory = get_session_factory()
    with factory() as session:
        yield session
