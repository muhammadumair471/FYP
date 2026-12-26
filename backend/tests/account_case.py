"""Fictional end-to-end onboarding through the restricted runtime login."""

import os
import secrets
import unittest
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.database.session import get_engine, postgres_url
from app.main import create_app
from scripts.database import owner_engine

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
class AccountCase(unittest.IsolatedAsyncioTestCase):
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
            transport=ASGITransport(
                app=create_app(config), client=(f"test-{uuid4()}", 1234)
            ),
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
