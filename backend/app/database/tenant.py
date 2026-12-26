"""Request-scoped access for a verified user in one active company."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.database.session import get_session_factory
from app.models import CompanyMember


@contextmanager
def company_session(
    actor_id: UUID, company_id: UUID, *, engine: Engine | None = None
) -> Iterator[Session]:
    """Use a fresh identity map. actor_id must come from authenticated server state."""
    if not isinstance(actor_id, UUID) or not isinstance(company_id, UUID):
        raise TypeError("Expected UUIDs for actor and company")
    factory = sessionmaker(engine) if engine is not None else get_session_factory()
    with factory.begin() as session:
        session.execute(
            text(
                "SELECT set_config('dispatch.user_id', :actor, true), "
                "set_config('dispatch.company_id', :company, true)"
            ),
            {"actor": str(actor_id), "company": str(company_id)},
        )
        # Membership RLS also checks account and company suspension.
        membership = session.scalar(
            select(CompanyMember.id).where(
                CompanyMember.company_id == company_id,
                CompanyMember.user_id == actor_id,
                CompanyMember.status == "active",
            )
        )
        if membership is None:
            raise PermissionError("Company access denied")
        yield session
