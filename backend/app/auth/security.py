import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException, Request

ACCESS_SECONDS = 900
SESSION_SECONDS = 7 * 24 * 3600
COOKIE = "dispatch_refresh"
PATH = "/api/v1/auth"
ISSUER = "dispatch-ai"
AUDIENCE = "dispatch-api"
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe(32))
# Bound the simultaneous memory cost of Argon2 per worker.
slots = BoundedSemaphore(2)


def encode_password(password: str) -> str:
    with slots:
        return hasher.hash(password)


def matches(encoded: str | None, password: str) -> bool:
    usable = encoded and encoded.startswith("$argon2id$")
    with slots:
        try:
            valid = hasher.verify(encoded if usable else dummy, password)
        except (InvalidHashError, VerificationError):
            return False
    return bool(usable and valid)


def key(request: Request) -> bytes:
    secret = request.app.state.settings.jwt_secret
    raw = secret.get_secret_value().encode() if secret else b""
    if len(raw) < 32 or raw.startswith(b"<"):
        raise HTTPException(503)
    return raw


def issue(secret: bytes, user: UUID, sid: UUID, kind: str, expiry: int) -> str:
    return jwt.encode(
        {
            "sub": str(user),
            "sid": str(sid),
            "jti": str(uuid4()),
            "kind": kind,
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": datetime.now(UTC),
            "exp": expiry,
        },
        secret,
        algorithm="HS256",
    )


def read_token(secret: bytes, token: str, kind: str) -> tuple[UUID, UUID, int]:
    if not token or len(token) > 2048:
        raise HTTPException(401)
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={
                "require": ["sub", "sid", "jti", "kind", "iat", "exp", "iss", "aud"]
            },
        )
        if claims["kind"] != kind:
            raise ValueError
        return UUID(claims["sub"]), UUID(claims["sid"]), int(claims["exp"])
    except (
        jwt.InvalidTokenError,
        ValueError,
        TypeError,
        AttributeError,
        OverflowError,
    ):
        raise HTTPException(401) from None


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def csrf(secret: bytes, token: str) -> str:
    return hmac.digest(secret, b"csrf:" + token.encode(), "sha256").hex()


def access_expiry() -> int:
    return int((datetime.now(UTC) + timedelta(seconds=ACCESS_SECONDS)).timestamp())
