"""Check the container credential boundary without reading actual secret files."""

import os
import secrets
import unittest
from unittest.mock import patch

from account_case import AccountCase
from sqlalchemy.engine import make_url

from scripts import container

TARGET = {"DB_HOST": "db", "DB_PORT": "5432", "DB_NAME": "dispatch_ai"}


class ContainerTests(unittest.TestCase):
    def test_reject_missing_or_short_secrets(self):
        with (
            patch("pathlib.Path.read_text", return_value="short"),
            self.assertRaises(RuntimeError),
        ):
            container.secret("jwt_secret")

    @patch.dict(os.environ, TARGET, clear=True)
    def test_api_uses_only_runtime_and_jwt(self):
        password = secrets.token_hex(20) + "@:/?#%"
        values = {"runtime_password": password, "jwt_secret": secrets.token_hex(32)}
        with (
            patch.object(container, "secret", side_effect=values.__getitem__),
            patch("os.execv") as launch,
        ):
            container.main("serve")
        url = make_url(os.environ["DATABASE_URL"])
        self.assertEqual(
            (url.host, url.port, url.database, url.username),
            ("db", 5432, "dispatch_ai", "dispatch_app"),
        )
        self.assertTrue(url.password == password)
        self.assertNotIn("MIGRATION_DATABASE_URL", os.environ)
        self.assertTrue(os.environ["JWT_SECRET"] == values["jwt_secret"])
        self.assertNotIn(password, str(launch.call_args))
        launch.assert_called_once()

    @patch.dict(os.environ, TARGET, clear=True)
    def test_migration_grants_only_after_upgrade(self):
        with (
            patch.object(
                container, "secret", return_value=secrets.token_hex(32)
            ) as read,
            patch("alembic.command.upgrade", side_effect=RuntimeError),
            patch("scripts.grant_runtime.main") as grant,
        ):
            with self.assertRaises(RuntimeError):
                container.main("migrate")
            grant.assert_not_called()
            read.assert_called_once_with("owner_password")
            self.assertEqual(
                make_url(os.environ["MIGRATION_DATABASE_URL"]).username,
                "dispatch_owner",
            )
            self.assertIsNone(make_url(os.environ["DATABASE_URL"]).password)
            self.assertNotIn("JWT_SECRET", os.environ)


class CatalogTests(AccountCase):
    async def test_catalog_for_fresh_shipment_and_repeat(self):
        from sqlalchemy import select, update

        from app.models import VehicleCategory
        from app.routing.pakistan import CITIES

        with self.engine.begin() as db:
            container.populate_catalog(db)
            container.populate_catalog(db)
        _, token = await self.account()
        categories = await self.call(token, "GET", "vehicle-categories?limit=100", 200)
        for label in container.DEFAULT_CATEGORIES:
            rows = [r for r in categories["items"] if r["label"] == label]
            self.assertEqual(len(rows), 1)
            self.assertNotIn("capacity_kg", rows[0])
        locations = await self.call(token, "GET", "locations?limit=100", 200)
        self.assertTrue(
            {city for _, city, _, _ in CITIES}
            <= {r["city"] for r in locations["items"]}
        )
        with self.engine.connect() as db:
            target = VehicleCategory.label == "22 Wheeler"
            db.execute(update(VehicleCategory).where(target).values(status="retired"))
            container.populate_catalog(db)
            self.assertEqual(
                db.scalar(select(VehicleCategory.status).where(target)), "retired"
            )
            db.rollback()
