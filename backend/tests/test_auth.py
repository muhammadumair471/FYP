"""Run HTTP flows against a disposable PostgreSQL database, never real users."""

import os
import secrets
import unittest
from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import Depends
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.auth.dependencies import require_company, require_role
from app.auth.security import COOKIE, issue, read_token
from app.core.config import Settings
from app.main import create_app
from app.models import Vehicle
from scripts.database import owner_engine
from scripts.seed_demo import demo_id

ORIGIN = "https://web.example.com"
BASE = "/api/v1"
AUTH = BASE + "/auth"
ME = BASE + "/users/me"


@unittest.skipUnless(
    os.getenv("DISPATCH_AUTH_TEST") == "1", "requires a scratch database"
)
class AuthTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.secret = secrets.token_urlsafe(48)
        config = Settings(jwt_secret=self.secret, cors_origins=[ORIGIN])
        self.engine = owner_engine()
        self.addCleanup(self.engine.dispose)
        from app.database.session import get_engine, postgres_url

        url = postgres_url(config.database_url)
        self.addCleanup(get_engine(config.database_url).dispose)
        self.assertTrue(url.database.startswith("dispatch_scratch_"))
        self.assertEqual(
            (url.host, url.port, url.database),
            (self.engine.url.host, self.engine.url.port, self.engine.url.database),
        )
        app = create_app(config)
        app.get(
            "/company/{company_id}/bid",
            dependencies=[Depends(require_company(bid=True))],
        )(allowed)
        for role in ("admin", "customer", "transporter"):
            app.get("/check/" + role, dependencies=[Depends(require_role(role))])(
                allowed
            )
        for role in ("owner", "dispatcher", "driver"):
            app.get(
                "/company/{company_id}/" + role,
                dependencies=[Depends(require_company(role))],
            )(allowed)

        @app.get("/company/{company_id}/vehicles")
        def fleet(
            db: Annotated[Session, Depends(require_company("owner", "dispatcher"))],
        ):
            return list(db.scalars(select(Vehicle.company_id)))

        self.client = AsyncClient(
            transport=ASGITransport(app=app),
            base_url="https://api.example.com",
            headers={"Origin": ORIGIN},
        )
        self.addAsyncCleanup(self.client.aclose)
        self.credentials = {
            "email": f"fictional-{uuid4().hex}@example.com",
            "password": secrets.token_urlsafe(20),
        }
        self.signup = {
            **self.credentials,
            "full_name": "Fictional test",
            "initial_role": "customer",
        }
        self.company = "/company/" + str(demo_id("company-a"))

    async def start(self):
        response = await self.client.post(AUTH + "/register", json=self.signup)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertNotIn("password", response.text)
        self.actor = response.json()["id"]
        result = await self.client.post(AUTH + "/login", json=self.credentials)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertNotIn("password", result.text)
        self.token = result.json()["access_token"]
        self.headers = {"Authorization": "Bearer " + self.token}
        self.csrf = {"X-CSRF-Token": result.json()["csrf_token"]}
        self.assertTrue(
            all(
                v in result.headers["set-cookie"].lower()
                for v in ("secure", "httponly", "samesite=strict")
            )
        )
        self.assertEqual(result.headers["cache-control"], "no-store")

    async def get(self, path):
        return await self.client.get(path, headers=self.headers)

    async def test_login_and_wrong_password(self):
        self.signup.update(
            initial_role="transporter", email=self.credentials["email"].upper()
        )
        await self.start()
        user = (await self.get(ME)).json()
        self.assertTrue(user["personal_carrier_id"])
        self.assertEqual(user["roles"], ["transporter"])
        self.assertNotIn("password_hash", user)
        with self.engine.connect() as db:
            encoded = db.scalar(
                text("SELECT password_hash FROM dispatch.users WHERE id=:id"),
                {"id": self.actor},
            )
            self.assertTrue(encoded.startswith("$argon2id$"))
        self.assertEqual(
            (await self.client.post(AUTH + "/register", json=self.signup)).status_code,
            409,
        )
        for email in (self.credentials["email"], "missing@example.com"):
            bad = await self.client.post(
                AUTH + "/login", json={"email": email, "password": "incorrect"}
            )
            self.assertEqual(bad.status_code, 401)
            self.assertEqual(bad.json()["error"]["code"], "UNAUTHENTICATED")

    async def test_bad_registration(self):
        for override in (
            {"initial_role": "admin"},
            {"initial_role": "owner"},
            {"password": "tiny"},
            {"roles": ["admin"]},
            {"password": "x" * 129},
        ):
            result = await self.client.post(
                AUTH + "/register", json={**self.signup, **override}
            )
            self.assertEqual(result.status_code, 422)
            self.assertNotIn(self.credentials["password"], result.text)
            self.assertNotIn("tiny", result.text)

    async def test_expired_invalid_or_missing(self):
        await self.start()
        actor, sid, exp = read_token(self.secret.encode(), self.token, "access")
        expired = issue(
            self.secret.encode(),
            actor,
            sid,
            "access",
            int(datetime.now(UTC).timestamp()) - 1,
        )
        forged = issue(secrets.token_bytes(48), actor, sid, "access", exp)
        for token in (expired, forged, "bad.token", self.client.cookies[COOKIE]):
            self.assertEqual(
                (
                    await self.client.get(
                        ME, headers={"Authorization": "Bearer " + token}
                    )
                ).status_code,
                401,
            )
        self.assertEqual((await self.client.get(ME)).status_code, 401)

    async def test_roles_and_suspension(self):
        await self.start()
        self.assertEqual((await self.get("/check/customer")).status_code, 200)
        self.assertEqual((await self.get("/check/admin")).status_code, 403)
        self.assertEqual((await self.get("/check/transporter")).status_code, 403)
        with self.engine.begin() as db:
            db.execute(
                text(
                    "INSERT INTO dispatch.user_roles(user_id,role) VALUES(:id,'admin'),(:id,'transporter')"
                ),
                {"id": self.actor},
            )
        for role in ("admin", "transporter", "customer"):
            self.assertEqual((await self.get("/check/" + role)).status_code, 200)
        self.assertEqual((await self.get(self.company + "/vehicles")).status_code, 404)
        with self.engine.begin() as db:
            db.execute(
                text("UPDATE dispatch.users SET status='suspended' WHERE id=:id"),
                {"id": self.actor},
            )
        self.assertEqual((await self.get(ME)).status_code, 401)

    async def test_company_permissions(self):
        await self.start()
        with self.engine.begin() as db:
            db.execute(
                text(
                    "INSERT INTO dispatch.company_members(company_id,user_id,is_driver,status) VALUES(:c,:id,true,'active')"
                ),
                {"c": demo_id("company-a"), "id": self.actor},
            )
        self.assertEqual((await self.get(self.company + "/driver")).status_code, 200)
        self.assertEqual((await self.get(self.company + "/vehicles")).status_code, 403)
        self.assertEqual((await self.get(self.company + "/owner")).status_code, 403)
        with self.engine.begin() as db:
            db.execute(
                text(
                    "UPDATE dispatch.company_members SET is_owner=true,is_dispatcher=true,can_bid=true WHERE user_id=:id"
                ),
                {"id": self.actor},
            )
        for role in ("owner", "dispatcher", "driver"):
            self.assertEqual(
                (await self.get(self.company + "/" + role)).status_code, 200
            )
        self.assertEqual((await self.get(self.company + "/bid")).status_code, 403)
        activated = await self.client.post(
            ME + "/roles",
            json={"role": "transporter"},
            headers={**self.headers, "Idempotency-Key": str(uuid4())},
        )
        self.assertEqual(activated.status_code, 200)
        self.assertEqual((await self.get(self.company + "/bid")).status_code, 200)
        roles = (await self.get(ME + "/roles")).json()["memberships"][0]["roles"]
        self.assertEqual(set(roles), {"owner", "dispatcher", "driver"})
        self.assertEqual(
            (await self.get(self.company + "/vehicles")).json(),
            [str(demo_id("company-a"))] * 2,
        )
        self.assertEqual(
            (
                await self.get("/company/" + str(demo_id("company-b")) + "/vehicles")
            ).status_code,
            404,
        )
        with self.engine.begin() as db:
            db.execute(
                text(
                    "UPDATE dispatch.company_members SET status='revoked' WHERE user_id=:id"
                ),
                {"id": self.actor},
            )
        self.assertEqual((await self.get(self.company + "/vehicles")).status_code, 404)

    async def test_csrf_and_logout(self):
        await self.start()
        self.assertEqual((await self.client.post(AUTH + "/refresh")).status_code, 403)
        self.assertEqual(
            (
                await self.client.post(
                    AUTH + "/logout",
                    headers={**self.csrf, "Origin": "https://other.example.com"},
                )
            ).status_code,
            403,
        )
        self.assertEqual(
            (await self.client.post(AUTH + "/logout", headers=self.csrf)).status_code,
            204,
        )
        self.assertNotIn(COOKIE, self.client.cookies)
        self.assertEqual((await self.get(ME)).status_code, 401)

    async def test_refresh_replay(self):
        await self.start()
        old = self.client.cookies[COOKIE]
        result = await self.client.post(AUTH + "/refresh", headers=self.csrf)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertNotEqual(old, self.client.cookies[COOKIE])
        self.headers = {"Authorization": "Bearer " + result.json()["access_token"]}
        self.assertEqual((await self.get(ME)).status_code, 200)
        self.client.cookies.clear()
        self.client.cookies.set(COOKIE, old)
        self.assertEqual(
            (await self.client.post(AUTH + "/refresh", headers=self.csrf)).status_code,
            401,
        )
        self.assertEqual((await self.get(ME)).status_code, 401)


def allowed():
    return True
