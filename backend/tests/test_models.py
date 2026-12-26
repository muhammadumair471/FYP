"""Live tests require both local DSNs and the fictional fixture."""

import os
import unittest
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, configure_mappers

from app.database.base import Base
from app.database.session import get_session_factory
from app.database.tenant import company_session
from app.models import Driver, Expense, Load, Trip, User, UserRole, Vehicle
from scripts.database import owner_engine
from scripts.seed_demo import demo_id


class ModelTests(unittest.TestCase):
    def test_schema(self):
        configure_mappers()
        self.assertEqual(len(Base.metadata.tables), 34)
        for table in Base.metadata.tables.values():
            self.assertEqual(table.schema, "dispatch")
            self.assertEqual(list(table.primary_key.columns.keys()), ["id"])
            self.assertIs(table.c.id.type.python_type, UUID)
            self.assertTrue({"created_at", "updated_at"} <= set(table.c.keys()))


@unittest.skipUnless(
    os.getenv("DISPATCH_TEST_SEEDED") == "1", "needs fictional PostgreSQL seed"
)
class PostgreSQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = owner_engine()
        cls.addClassCleanup(cls.engine.dispose)
        cls.addClassCleanup(get_session_factory().kw["bind"].dispose)

    def test_marketplace(self):
        with Session(self.engine) as session:
            user = session.get(User, demo_id("owner-a"))
            self.assertEqual(
                {item.role for item in user.roles}, {"customer", "transporter"}
            )
            for index in range(2):
                load = session.get(Load, demo_id(f"load-{index}"))
                self.assertEqual(len({offer.carrier_id for offer in load.offers}), 2)
                self.assertEqual(load.customer.id, demo_id("customer"))

    def test_guessed_keys_and_transaction_cleanup(self):
        for own, other in (("a", "b"), ("b", "a")):
            with company_session(
                demo_id(f"owner-{own}"), demo_id(f"company-{own}")
            ) as session:
                vehicles = session.scalars(select(Vehicle)).all()
                self.assertEqual({v.capacity_kg for v in vehicles}, {3000, 5000})
                self.assertEqual(len(vehicles), 2)
                self.assertEqual(len(session.scalars(select(Driver)).all()), 2)
                trip = session.scalars(select(Trip)).one()
                self.assertEqual(
                    trip.window_.upper - trip.window_.lower, timedelta(hours=3)
                )
                self.assertEqual(
                    [e.id for e in trip.expenses], [demo_id(f"expense-{own}")]
                )
                for model, key in (
                    (Vehicle, f"vehicle-{other}-0"),
                    (Driver, f"driver-row-{other}-0"),
                    (Trip, f"trip-{other}"),
                    (Expense, f"expense-{other}"),
                ):
                    self.assertIsNone(session.get(model, demo_id(key)))
            with get_session_factory()() as session:
                self.assertIsNone(session.scalar(select(Vehicle.id)))

    def test_foreign_company_denied(self):
        with (
            self.assertRaises(PermissionError),
            company_session(demo_id("owner-a"), demo_id("company-b")),
        ):
            self.fail("Unauthorized company selected")

    def test_driver_cannot_read_roster_or_costs(self):
        with company_session(demo_id("driver-a-0"), demo_id("company-a")) as session:
            for model in (Driver, Vehicle, Expense):
                self.assertIsNone(session.scalar(select(model.id)))

    def test_constraint_failures(self):
        for field, value, code in (
            ("trip_id", demo_id("trip-b"), "23503"),
            ("status", "invalid", "23514"),
        ):
            with Session(self.engine) as session:
                setattr(session.get(Expense, demo_id("expense-a")), field, value)
                with self.assertRaises(IntegrityError) as error:
                    session.flush()
                self.assertEqual(error.exception.orig.sqlstate, code)

    def test_revocation_preserves_history(self):
        with Session(self.engine) as session:
            role = session.get(UserRole, demo_id("second-role"))
            role.revoked_at = datetime.now(UTC)
            session.flush()
            role.revoked_at = None
            with self.assertRaises(IntegrityError) as error:
                session.flush()
            self.assertEqual(error.exception.orig.sqlstate, "23514")
