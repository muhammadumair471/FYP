"""Fictional end-to-end onboarding through the restricted runtime login."""

import os
import secrets
import unittest
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.core.config import Settings
from app.database.session import get_engine, postgres_url
from app.main import create_app
from scripts.database import owner_engine
from scripts.seed_demo import demo_id

ME = "/users/me"
CO = "/companies"
DRIVER = {
    "is_driver": True,
    "is_owner": False,
    "is_dispatcher": False,
    "can_bid": False,
}


@unittest.skipUnless(
    os.getenv("DISPATCH_AUTH_TEST") == "1", "requires scratch PostgreSQL"
)
class OnboardingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        config = Settings(jwt_secret=secrets.token_urlsafe(48))
        self.engine = owner_engine()
        self.addCleanup(self.engine.dispose)
        url = postgres_url(config.database_url)
        self.addCleanup(get_engine(config.database_url).dispose)
        self.assertTrue(url.database.startswith("dispatch_scratch_"))
        self.assertEqual(
            (url.host, url.port, url.database),
            (self.engine.url.host, self.engine.url.port, self.engine.url.database),
        )
        self.client = AsyncClient(
            transport=ASGITransport(app=create_app(config)),
            base_url="https://api.example.com/api/v1/",
        )
        self.addAsyncCleanup(self.client.aclose)

    async def account(self):
        email = f"fictional-{uuid4().hex}@example.com"
        creds = {"email": email, "password": secrets.token_urlsafe(20)}
        r = await self.client.post(
            "auth/register",
            json={**creds, "initial_role": "customer", "full_name": "Fictional User"},
        )
        self.assertEqual(r.status_code, 201, r.text)
        login = await self.client.post("auth/login", json=creds)
        return email, login.json()["access_token"]

    async def call(self, token, method, path, expected, body=None, retry=None):
        headers = {"Authorization": "Bearer " + token}
        if method != "GET":
            headers["Idempotency-Key"] = str(retry or uuid4())
        response = await self.client.request(
            method, path.lstrip("/"), headers=headers, json=body
        )
        self.assertEqual(response.status_code, expected, (method, path, response.text))
        self.assertNotIn("password_hash", response.text)
        return response.json() if response.content else None

    async def test_profile_and_independent_carrier(self):
        _, user = await self.account()
        updated = await self.call(
            user,
            "PATCH",
            ME,
            200,
            {"phone": "+920000000000", "full_name": "  Fictional Operator "},
        )
        self.assertEqual(updated["full_name"], "Fictional Operator")
        self.assertIsNone(
            (await self.call(user, "PATCH", ME, 200, {"phone": None}))["phone"]
        )
        for body in (
            {"roles": ["admin"]},
            {"email": "fake@example.com"},
            {"full_name": " "},
            {},
            {"phone": "bad"},
        ):
            await self.call(user, "PATCH", ME, 422, body)
        await self.call(user, "POST", ME + "/roles", 422, {"role": "admin"})
        profile = await self.call(
            user, "POST", ME + "/roles", 200, {"role": "transporter"}
        )
        self.assertEqual(profile["roles"], ["customer", "transporter"])
        self.assertTrue(profile["personal_carrier_id"])
        self.assertEqual((await self.call(user, "GET", CO, 200))["items"], [])

    async def test_company_and_retries(self):
        _, user = await self.account()
        body = {
            "name": "Fictional Fleet",
            "operating_areas": ["Lahore", "Faisalabad"],
            "contact_email": "ops@example.com",
            "contact_phone": "+920000000000",
            "address": "Fictional depot",
        }
        retry = uuid4()
        company = await self.call(user, "POST", CO, 201, body, retry)
        self.assertEqual(company, await self.call(user, "POST", CO, 201, body, retry))
        self.assertEqual(company["operating_areas"], body["operating_areas"])
        self.assertEqual(company["verification_status"], "pending")
        await self.call(user, "POST", CO, 409, {"name": "Different"}, retry)
        path = CO + "/" + company["id"]
        for data in (
            {"verification_status": "verified"},
            {"status": "active"},
            {"operating_areas": ["Lahore", " lahore "]},
            {"name": None},
        ):
            await self.call(user, "PATCH", path, 422, data)
        with self.engine.begin() as db:
            db.execute(
                text(
                    "UPDATE dispatch.companies SET verification_status='verified' WHERE id=:id"
                ),
                {"id": company["id"]},
            )
        result = await self.call(user, "PATCH", path, 200, {"contact_email": None})
        self.assertIsNone(result["contact_email"])
        self.assertEqual(result["verification_status"], "pending")
        roster = (await self.call(user, "GET", path + "/members", 200))["items"]
        self.assertTrue(roster[0]["is_owner"])
        member = path + "/members/" + roster[0]["id"]
        await self.call(user, "DELETE", member, 409)
        await self.call(user, "PATCH", member, 409, DRIVER)
        await self.call(user, "POST", CO, 201, {"name": "Fictional B"})
        cursor = (await self.call(user, "GET", CO + "?limit=1", 200))["next_cursor"]
        self.assertTrue(cursor)
        self.assertEqual(
            (await self.call(user, "GET", CO + "?cursor=" + cursor, 200))["items"][0][
                "id"
            ],
            company["id"],
        )
        await self.call(user, "GET", CO + "?cursor=" + cursor + "x", 400)

    async def test_invite_accept_replace_revoke(self):
        _, owner = await self.account()
        email, user = await self.account()
        _, other = await self.account()
        personal = await self.call(
            user, "POST", ME + "/roles", 200, {"role": "transporter"}
        )
        company = await self.call(owner, "POST", CO, 201, {"name": "Fictional A"})
        path = CO + "/" + company["id"]
        members = path + "/members"
        invitation = {"email": email, "is_dispatcher": True, "can_bid": True}
        await self.call(owner, "POST", members, 422, {"email": email})
        await self.call(owner, "POST", members, 422, {**invitation, "is_owner": "true"})
        record = await self.call(owner, "POST", members, 201, invitation)
        self.assertEqual(record["status"], "invited")
        await self.call(owner, "POST", members, 409, invitation)
        member = members + "/" + record["id"]
        await self.call(user, "GET", path, 404)
        await self.call(other, "POST", member + "/accept", 404)
        await self.call(user, "POST", member + "/accept", 422, {"is_owner": True})
        pending = await self.call(user, "GET", ME + "/invitations", 200)
        self.assertEqual(pending["items"][0]["membership_id"], record["id"])
        await self.call(user, "POST", member + "/accept", 200)
        self.assertEqual((await self.call(user, "GET", path, 200))["id"], company["id"])
        self.assertEqual(
            (await self.call(user, "GET", ME, 200))["personal_carrier_id"],
            personal["personal_carrier_id"],
        )
        self.assertNotEqual(personal["personal_carrier_id"], company["carrier_id"])
        await self.call(user, "GET", members, 403)
        await self.call(user, "PATCH", path, 403, {"name": "Denied"})
        await self.call(user, "PATCH", member, 403, {**DRIVER, "is_owner": True})
        await self.call(user, "POST", members, 403, invitation)
        await self.call(user, "DELETE", member, 403)
        foreign = await self.call(owner, "POST", CO, 201, {"name": "Fictional B"})
        await self.call(
            owner,
            "PATCH",
            CO + "/" + foreign["id"] + "/members/" + record["id"],
            404,
            DRIVER,
        )
        await self.call(owner, "PATCH", member, 200, DRIVER)
        self.assertEqual(
            (await self.call(user, "GET", ME + "/roles", 200))["memberships"][0][
                "roles"
            ],
            ["driver"],
        )
        await self.call(owner, "DELETE", member, 204)
        await self.call(user, "GET", path, 404)
        self.assertEqual(
            (await self.call(owner, "POST", members, 201, invitation))["status"],
            "invited",
        )
        await self.call(user, "GET", path, 404)

    async def test_assigned_driver_cannot_be_removed(self):
        _, token = await self.account()
        actor = (await self.call(token, "GET", ME, 200))["id"]
        cid = demo_id("company-a")
        with self.engine.begin() as db:
            db.execute(
                text("""
                INSERT INTO dispatch.company_members(company_id,user_id,is_owner,status)
                VALUES (:cid,:actor,true,'active')
            """),
                {"cid": cid, "actor": actor},
            )
            db.execute(
                text("""
                INSERT INTO dispatch.assignments(company_id,trip_id,vehicle_id,driver_id,assigned_by,window_,status)
                SELECT company_id,id,:vehicle,:driver,:actor,window_,'reserved'
                FROM dispatch.trips WHERE id=:trip
            """),
                {
                    "vehicle": demo_id("vehicle-a-0"),
                    "driver": demo_id("driver-row-a-0"),
                    "actor": actor,
                    "trip": demo_id("trip-a"),
                },
            )
        member = f"{CO}/{cid}/members/{demo_id('member-a-0')}"
        await self.call(token, "DELETE", member, 409)
        await self.call(
            token,
            "PATCH",
            member,
            409,
            {**DRIVER, "is_driver": False, "is_dispatcher": True},
        )

    async def test_foreign_company_and_missing_session(self):
        _, user = await self.account()
        path = CO + "/" + str(demo_id("company-a"))
        self.assertEqual((await self.client.get("companies")).status_code, 401)
        await self.call(user, "GET", path, 404)
        await self.call(user, "GET", path + "/members", 404)
        await self.call(user, "PATCH", path, 404, {"name": "Denied"})
