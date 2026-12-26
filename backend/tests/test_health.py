import os
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.database.session import get_session, get_session_factory
from app.main import create_app


def client_for(config: Settings) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=create_app(config)), base_url="http://test")


class HealthTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        config = Settings(_env_file=None, cors_origins=[
            "http://localhost:5173", "http://localhost:8081"
        ])
        self.client = client_for(config)
        self.addAsyncCleanup(self.client.aclose)

    async def test_liveness_needs_no_database(self):
        for path in ("/health", "/api/v1/health"):
            with self.subTest(path=path):
                result = await self.client.get(path)
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.json(), {"status": "ok"})

    async def test_docs_and_schema(self):
        docs = await self.client.get("/docs")
        self.assertEqual(docs.status_code, 200)
        self.assertIn("SwaggerUIBundle", docs.text)
        schema = (await self.client.get("/openapi.json")).json()
        self.assertEqual(schema["info"]["title"], "Dispatch AI")
        self.assertTrue({"/health", "/api/v1/health", "/api/v1/health/db",
                         "/api/v1/auth/login", "/api/v1/users/me"} <= set(schema["paths"]))

    async def test_browser_origins(self):
        for origin in ("http://localhost:5173", "http://localhost:8081"):
            result = await self.client.options("/api/v1/health", headers={
                "Origin": origin, "Access-Control-Request-Method": "GET"
            })
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.headers["access-control-allow-origin"], origin)

    async def test_unknown_origin_is_not_allowed(self):
        headers = {"Origin": "https://other.example.invalid"}
        result = await self.client.get("/health", headers=headers)
        self.assertNotIn("access-control-allow-origin", result.headers)
        headers["Access-Control-Request-Method"] = "GET"
        response = await self.client.options("/health", headers=headers)
        self.assertEqual(response.status_code, 400)

    async def test_environment_replaces_local_origins(self):
        with patch.dict(os.environ, {"CORS_ORIGINS": '["https://web.example.invalid"]'}):
            async with client_for(Settings()) as client:
                for origin, allowed in (
                    ("https://web.example.invalid", True),
                    ("http://localhost:5173", False),
                ):
                    response = await client.get("/health", headers={"Origin": origin})
                    self.assertEqual("access-control-allow-origin" in response.headers, allowed)

    async def test_invalid_origins(self):
        for origin in ("*", "https://*.example.invalid", "http://localhost:5173/path"):
            with self.subTest(origin=origin), self.assertRaises(ValidationError):
                Settings(_env_file=None, cors_origins=[origin])

    async def test_session_configuration(self):
        get_session_factory.cache_clear()
        self.addCleanup(get_session_factory.cache_clear)
        with patch("app.database.session.settings") as config:
            config.database_url = None
            with self.assertRaises(RuntimeError):
                get_session_factory()
            config.database_url = SecretStr("sqlite:///example.db")
            with self.assertRaises(ValueError):
                get_session_factory()
            config.database_url = SecretStr("postgresql://localhost/demo")
            sessions = get_session()
            try:
                self.assertEqual(next(sessions).get_bind().dialect.driver, "psycopg")
            finally:
                sessions.close()
