from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.auth.schemas import CompanyRole, GlobalRole, Profile
from app.auth.security import key, read_token
from app.database.session import get_engine
from app.database.tenant import company_session
from app.models import CompanyMember


def auth_db(request: Request) -> Iterator[Session]:
    config = request.app.state.settings
    if not config.database_url:
        raise HTTPException(503)
    with Session(get_engine(config.database_url)) as db:
        yield db


def profile(db: Session, actor: UUID, sid: UUID | None) -> Profile:
    row = (
        db.execute(
            text("SELECT * FROM dispatch_auth.principal(:actor,:sid)"),
            {"actor": actor, "sid": sid},
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise HTTPException(401)
    return Profile.model_validate(row)


def current_user(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
    db: Annotated[Session, Depends(auth_db)],
) -> Profile:
    if not credentials:
        raise HTTPException(401)
    actor, sid, _ = read_token(key(request), credentials.credentials, "access")
    result = profile(db, actor, sid)
    # Release the connection before a separate company transaction.
    db.rollback()
    return result


def require_role(*allowed: GlobalRole):
    """Accept any one listed global grant. Admin requires explicit inclusion."""

    def check(user: Annotated[Profile, Depends(current_user)]) -> Profile:
        if not set(allowed).intersection(user.roles):
            raise HTTPException(403)
        return user

    return check


def require_company(*allowed: CompanyRole, bid: bool = False):
    """Yield only the checked transaction. Driver queries must also filter by assignment."""
    if not allowed and not bid:
        raise ValueError("Specify a company permission")

    def check(
        company_id: UUID,
        request: Request,
        user: Annotated[Profile, Depends(current_user)],
    ) -> Iterator[Session]:
        try:
            with company_session(
                user.id,
                company_id,
                engine=get_engine(request.app.state.settings.database_url),
            ) as db:
                member = db.scalars(
                    select(CompanyMember).where(
                        CompanyMember.company_id == company_id,
                        CompanyMember.user_id == user.id,
                        CompanyMember.status == "active",
                    )
                ).one()
                flags = {
                    "owner": member.is_owner,
                    "dispatcher": member.is_dispatcher,
                    "driver": member.is_driver,
                }
                if (allowed and not any(flags[role] for role in allowed)) or (
                    bid and (not member.can_bid or "transporter" not in user.roles)
                ):
                    raise HTTPException(403)
                yield db
        except PermissionError:
            raise HTTPException(404) from None

    return check
