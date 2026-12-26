import hmac
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import security as sec
from app.auth.dependencies import auth_db, current_user, profile
from app.auth.limits import throttle
from app.auth.schemas import Grants, Login, Profile, Registration, Tokens

router = APIRouter(tags=["Authentication"])


def check_origin(request: Request, required: bool = False):
    origin = request.headers.get("origin")
    allowed = {str(url).rstrip("/") for url in request.app.state.settings.cors_origins}
    if (required or origin is not None) and origin not in allowed:
        raise HTTPException(403)


@router.post("/auth/register", status_code=201)
def register(
    body: Registration, request: Request, db: Annotated[Session, Depends(auth_db)]
) -> Profile:
    check_origin(request)
    sec.key(request)
    throttle(request, body.email)
    encoded = sec.encode_password(body.password.get_secret_value())
    try:
        with db.begin():
            actor = db.scalar(
                text(
                    "SELECT dispatch_auth.register_account(:email,:name,:encoded,:role)"
                ),
                {
                    "email": body.email,
                    "name": body.full_name,
                    "encoded": encoded,
                    "role": body.initial_role,
                },
            )
            return profile(db, actor, None)
    except IntegrityError as exc:
        if exc.orig.sqlstate == "23505":
            raise HTTPException(409) from None
        raise


def respond(
    response: Response, secret: bytes, actor: UUID, sid: UUID, refresh: str, expiry: int
) -> Tokens:
    now = int(datetime.now(UTC).timestamp())
    end = min(sec.access_expiry(), expiry)
    response.set_cookie(
        sec.COOKIE,
        refresh,
        max_age=expiry - now,
        path=sec.PATH,
        secure=True,
        httponly=True,
        samesite="strict",
    )
    return Tokens(
        access_token=sec.issue(secret, actor, sid, "access", end),
        expires_in=end - now,
        csrf_token=sec.csrf(secret, refresh),
    )


@router.post("/auth/login")
def login(
    body: Login,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(auth_db)],
) -> Tokens:
    check_origin(request)
    secret = sec.key(request)
    throttle(request, body.email)
    row = db.execute(
        text("SELECT * FROM dispatch_auth.credentials(:email)"), {"email": body.email}
    ).first()
    db.rollback()
    if (
        not sec.matches(
            row.password_hash if row else None, body.password.get_secret_value()
        )
        or not row
    ):
        raise HTTPException(401)
    sid = uuid4()
    expiry = int(datetime.now(UTC).timestamp()) + sec.SESSION_SECONDS
    refresh = sec.issue(secret, row.id, sid, "refresh", expiry)
    with db.begin():
        if not db.scalar(
            text("SELECT dispatch_auth.start_session(:actor,:sid,:digest,:expiry)"),
            {
                "actor": row.id,
                "sid": sid,
                "digest": sec.digest(refresh),
                "expiry": datetime.fromtimestamp(expiry, UTC),
            },
        ):
            raise HTTPException(401)
    return respond(response, secret, row.id, sid, refresh, expiry)


def refresh_context(
    request: Request,
    dispatch_refresh: Annotated[str | None, Cookie()] = None,
    x_csrf_token: Annotated[str | None, Header()] = None,
):
    check_origin(request, required=True)
    secret = sec.key(request)
    actor, sid, expiry = sec.read_token(secret, dispatch_refresh or "", "refresh")
    if not x_csrf_token or not hmac.compare_digest(
        x_csrf_token.encode(), sec.csrf(secret, dispatch_refresh).encode()
    ):
        raise HTTPException(403)
    return secret, actor, sid, expiry, dispatch_refresh


def rotate(db: Session, actor: UUID, sid: UUID, old: str, new: str | None):
    with db.begin():
        valid = db.scalar(
            text("SELECT dispatch_auth.rotate(:actor,:sid,:old,:new)"),
            {
                "actor": actor,
                "sid": sid,
                "old": sec.digest(old),
                "new": sec.digest(new) if new else None,
            },
        )
    # Commit the revocation even on reuse.
    if not valid:
        raise HTTPException(401)


@router.post("/auth/refresh")
def refresh(
    response: Response,
    ctx: Annotated[tuple, Depends(refresh_context)],
    db: Annotated[Session, Depends(auth_db)],
) -> Tokens:
    secret, actor, sid, expiry, old = ctx
    new = sec.issue(secret, actor, sid, "refresh", expiry)
    rotate(db, actor, sid, old, new)
    return respond(response, secret, actor, sid, new, expiry)


@router.post("/auth/logout", status_code=204)
def logout(
    response: Response,
    ctx: Annotated[tuple, Depends(refresh_context)],
    db: Annotated[Session, Depends(auth_db)],
):
    _, actor, sid, _, old = ctx
    rotate(db, actor, sid, old, None)
    response.delete_cookie(
        sec.COOKIE, path=sec.PATH, secure=True, httponly=True, samesite="strict"
    )


@router.get("/users/me")
def me(user: Annotated[Profile, Depends(current_user)]) -> Profile:
    return user


@router.get("/users/me/roles")
def grants(
    user: Annotated[Profile, Depends(current_user)],
    db: Annotated[Session, Depends(auth_db)],
) -> Grants:
    rows = db.execute(
        text("SELECT * FROM dispatch_auth.memberships(:actor)"), {"actor": user.id}
    )
    return Grants(global_roles=user.roles, memberships=list(rows.mappings()))
