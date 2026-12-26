"""HTTP boundary checks with no live network or database."""

import unittest
from unittest.mock import patch

from fastapi import HTTPException, Request
from httpx import ASGITransport, AsyncClient

from app.auth import limits
from app.auth.dependencies import auth_db
from app.core.config import Settings
from app.fleet.storage import MAX_REQUEST_BYTES
from app.main import create_app


class BoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        app = create_app(
            Settings(
                _env_file=None, database_url=None, cors_origins=["https://demo.example"]
            )
        )
        app.dependency_overrides[auth_db] = lambda: None
        self.client = AsyncClient(
            transport=ASGITransport(app=app), base_url="https://api.example/api/v1/"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_write_limit_before_validation(self):
        async def chunks():
            yield b" " * MAX_REQUEST_BYTES
            yield b"{}"

        for method in ("POST", "PATCH", "DELETE", "PUT"):
            response = await self.client.request(
                method,
                "auth/login",
                content=chunks(),
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(response.status_code, 413)
            self.assertEqual(response.json()["error"]["code"], "REQUEST_TOO_LARGE")
        response = await self.client.post(
            "auth/login", json={"password": "fictional-private-value"}
        )
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("fictional-private-value", response.text)

    async def test_default_headers(self):
        for path, status in (("health", 200), ("fictional-route", 404)):
            response = await self.client.get(path)
            self.assertEqual(response.status_code, status)
            self.assertIn("no-store", response.headers["cache-control"])
            self.assertEqual(response.headers["x-content-type-options"], "nosniff")

    def test_account_throttle_and_reset(self):
        request = Request({"type": "http", "client": ("fictional", 1234)})
        with (
            patch.object(limits, "_buckets", {}),
            patch.object(limits, "monotonic", return_value=0) as clock,
        ):
            for _ in range(10):
                limits.throttle(request, "fictional@example.com")
            with self.assertRaises(HTTPException) as blocked:
                limits.throttle(request, "fictional@example.com")
            self.assertEqual(blocked.exception.status_code, 429)
            clock.return_value = 61
            limits.throttle(request, "fictional@example.com")

    async def test_cors(self):
        for origin, expected in (
            ("https://demo.example", 200),
            ("https://other.example", 400),
        ):
            response = await self.client.options(
                "auth/login",
                headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
            )
            self.assertEqual(response.status_code, expected)
            self.assertEqual(
                response.headers.get("Access-Control-Allow-Origin"),
                origin if expected == 200 else None,
            )
