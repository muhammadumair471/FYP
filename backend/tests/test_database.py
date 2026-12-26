from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.database.base import Base
from app.database.session import postgres_url
from app.main import create_app
from app.models import VehicleCategory


class DatabaseTests(IsolatedAsyncioTestCase):
    async def probe(self, value=None):
        config = Settings(_env_file=None, database_url=value, cors_origins=[])
        async with AsyncClient(
            transport=ASGITransport(app=create_app(config)), base_url="http://test"
        ) as client:
            return await client.get("/api/v1/health/db")

    async def test_unconfigured_database(self):
        response = await self.probe()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})

    async def test_database_probe(self):
        with patch("app.api.v1.router.check_database", return_value=True) as query:
            response = await self.probe("postgresql://localhost/test")
        query.assert_called_once_with(SecretStr("postgresql://localhost/test"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertEqual(response.headers["cache-control"], "no-store")

    async def test_failed_connection_does_not_expose_details(self):
        error = OperationalError("private query", {}, Exception("private details"))
        with patch("app.api.v1.router.check_database", side_effect=error):
            response = await self.probe("postgresql://localhost/test")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})

    def test_driver_and_url_validation(self):
        url = postgres_url(SecretStr("postgresql://localhost/test"))
        self.assertEqual(url.drivername, "postgresql+psycopg")
        for invalid in ("sqlite:///demo", "postgresql://localhost", "bad-url"):
            with self.subTest(url=invalid), self.assertRaises(ValueError):
                postgres_url(SecretStr(invalid))

    def test_catalog_metadata(self):
        catalog = Base.metadata.tables["dispatch.vehicle_categories"]
        self.assertIs(catalog, VehicleCategory.__table__)
        self.assertNotIn("capacity_kg", catalog.columns)
        self.assertTrue(catalog.c.label.unique)
