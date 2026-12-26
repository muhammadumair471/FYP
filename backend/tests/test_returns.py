"""Fictional backhauls, city distances and rates only."""

import json
import os
import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from app.ai.matching.returns import Freight, Leg, ReturnPlan, ReturnSearch, rank
from trip_case import TripCase

from scripts.seed_demo import demo_id


class ReturnTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b, self.c, self.d = [uuid4() for _ in range(4)]
        self.now = datetime(2030, 1, 1, tzinfo=UTC)
        self.body = ReturnSearch(
            trip_id=uuid4(),
            return_by=self.now + timedelta(hours=6),
            remaining_capacity_kg=1000,
            pickup_radius_km=15,
            max_detour_km=20,
            handling_minutes=10,
            revenue_per_loaded_km_pkr="2",
            cost_per_total_km_pkr="1",
        )
        self.reverse = Freight(
            id=uuid4(),
            pickup_id=self.b,
            destination_id=self.a,
            weight=1000,
            pickup_start=self.now,
            pickup_end=self.now + timedelta(hours=1),
        )
        self.detour = self.reverse.model_copy(
            update={"id": uuid4(), "pickup_id": self.c, "destination_id": self.d}
        )
        self.plan = ReturnPlan(
            origin=self.b,
            home=self.a,
            ready=self.now,
            cutoff=self.body.return_by,
            capacity=1200,
            loads=[self.detour, self.reverse],
        )
        self.km = {
            (self.c, self.a): 90,
            (self.b, self.a): 100,
            (self.b, self.c): 10,
            (self.c, self.d): 90,
            (self.d, self.a): 20,
        }

    def run_search(self):
        def leg(a, b):
            km = 0 if a == b else self.km.get((a, b))
            return None if km is None else Leg(km=km, seconds=km * 60, source="manual")

        return rank(self.plan, self.body, leg).suggestions

    def test_reverse_and_detour(self):
        first, second = self.run_search()
        self.assertEqual(first.load_id, self.reverse.id)
        self.assertEqual(first.route_fit, 1)
        self.assertEqual(second.detour_km, 20)
        self.assertEqual(second.estimated_profit_pkr, Decimal("60.00"))
        self.body.max_detour_km = 19
        self.assertEqual(len(self.run_search()), 1)
        self.body.max_detour_km = 20
        self.body.pickup_radius_km = 9
        self.assertEqual(len(self.run_search()), 1)

    def test_route_service_scope_and_recheck(self):
        from unittest.mock import Mock

        from app.ai.return_router import returns
        from app.routing.service import Estimate

        company = uuid4()
        self.plan.loads = [self.reverse]
        self.plan.ready = datetime.now(UTC) + timedelta(hours=1)
        self.plan.cutoff = self.body.return_by = self.plan.ready + timedelta(hours=4)
        self.reverse.pickup_start = self.plan.ready
        self.reverse.pickup_end = self.plan.ready + timedelta(hours=1)
        svc, request = Mock(), Mock()
        request.app.state.settings.matching_routes = []
        estimate = request.app.state.routing.estimate
        estimate.return_value = Estimate(
            status="available", distance_m=120000, duration_s=3600
        )
        data = self.plan.model_dump()
        svc.db.scalar.side_effect = [
            True,
            data,
            data,
            True,
            data,
            {**data, "loads": []},
        ]
        with (
            patch("app.ai.return_router.Dispatch"),
            patch("app.ai.return_router.catalog", return_value={self.a: 1, self.b: 2}),
        ):
            result = returns(
                company, self.body, request, Mock(headers={}), svc, uuid4()
            )
            estimate.assert_called_once_with(2, 1, scope=f"company/{company}")
            self.assertEqual(result.suggestions[0].loaded_km, 120)
            self.assertIn("osrm", result.suggestions[0].sources)
            # A load booked during the provider call disappears on refresh.
            self.assertFalse(
                returns(
                    company, self.body, request, Mock(headers={}), svc, uuid4()
                ).suggestions
            )

    def test_times_and_capacity(self):
        self.plan.cutoff = self.now + timedelta(minutes=109)
        self.assertFalse(self.run_search())
        self.plan.cutoff = self.body.return_by
        self.detour.pickup_end = self.now + timedelta(minutes=10)
        self.assertEqual(len(self.run_search()), 1)
        self.reverse.pickup_end = self.now
        self.assertFalse(self.run_search())
        self.reverse.pickup_end = self.body.return_by
        self.body.remaining_capacity_kg = Decimal("999.999")
        self.assertFalse(self.run_search())

    def test_direction_and_unknowns(self):
        self.km[self.d, self.a] = 95
        self.body.max_detour_km = 500
        self.body.cost_per_total_km_pkr = None
        (only,) = self.run_search()
        self.assertIsNone(only.estimated_profit_pkr)
        self.km.clear()
        self.assertFalse(self.run_search())


class ReturnAPI(TripCase):
    def setUp(self):
        lanes = [
            {
                "origin": str(demo_id("Faisalabad")),
                "destination": str(demo_id("Lahore")),
                "minutes": 60,
                "km": 100,
            }
        ]
        with patch.dict(os.environ, MATCHING_ROUTES=json.dumps(lanes)):
            super().setUp()

    async def test_scope_and_closed(self):
        trip = await self.plan()
        path = self.root + "/ai/return-loads"
        body = {
            "trip_id": trip.split("/")[-1],
            "return_by": (self.start + timedelta(hours=14)).isoformat(),
            "remaining_capacity_kg": "2400",
            "max_detour_km": 0,
            "pickup_radius_km": 0,
            "handling_minutes": 10,
        }
        await self.call(self.driver, "POST", path, 403, body)
        stranger, _, _ = await self.transporter(company=True)
        await self.call(stranger, "POST", path, 404, body)
        await self.call(self.owner, "POST", path, 409, body)
        reservation = await self.call(
            self.owner, "POST", trip + "/assignments", 201, self.pair
        )
        await self.call(
            self.driver,
            "POST",
            self.root + "/assignments/" + reservation["id"] + "/acknowledge",
            200,
        )
        for event in ("pickup_started", "picked_up", "in_transit"):
            await self.milestone(trip, event)
        load = await self.publish(
            pickup_id=self.job["destination_id"],
            destination_id=self.job["pickup_id"],
            pickup_start=(self.start + timedelta(hours=9)).isoformat(),
            pickup_end=(self.start + timedelta(hours=11)).isoformat(),
        )
        await self.call(
            self.owner, "POST", path, 422, {**body, "remaining_capacity_kg": "2501"}
        )
        small = await self.call(
            self.owner, "POST", path, 200, {**body, "remaining_capacity_kg": "2000"}
        )
        self.assertFalse(small["suggestions"])
        result = await self.call(self.owner, "POST", path, 200, body)
        self.assertTrue(result["approval_required"])
        self.assertEqual([s["load_id"] for s in result["suggestions"]], [load])
        for private in (
            "address",
            "phone",
            "customer_id",
            "Fictional",
            "vehicle_id",
            "driver_id",
            "notes",
            "budget",
        ):
            self.assertNotIn(private, str(result))
        dispatcher, _ = await self.staff(False)
        await self.call(dispatcher, "POST", path, 403, body)
        await self.milestone(trip, "delivered")
        booked = await self.publish(
            pickup_id=self.job["destination_id"],
            destination_id=self.job["pickup_id"],
            pickup_start=(self.start + timedelta(hours=9)).isoformat(),
            pickup_end=(self.start + timedelta(hours=11)).isoformat(),
        )
        quote = await self.post(
            "loads/" + booked + "/offers",
            {
                **self.body,
                "estimated_pickup": (self.start + timedelta(hours=10)).isoformat(),
                "estimated_delivery": (self.start + timedelta(hours=12)).isoformat(),
            },
        )
        self.assertEqual(quote.status_code, 201, quote.text)
        q = quote.json()
        await self.call(
            self.customer,
            "POST",
            "offers/" + q["id"] + "/accept",
            201,
            {
                "load_id": booked,
                "expected_revision": q["revision"],
                "expected_price_pkr": q["price_pkr"],
            },
        )
        after = await self.call(self.owner, "POST", path, 200, body)
        self.assertEqual([s["load_id"] for s in after["suggestions"]], [load])
        await self.call(
            self.customer,
            "POST",
            "loads/" + load + "/cancel",
            200,
            {"reason": "Fictional change"},
        )
        self.assertFalse(
            (await self.call(self.owner, "POST", path, 200, body))["suggestions"]
        )
