"""Fictional routes in a disposable database only."""

import json
import os
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from trip_case import TripCase

from scripts.seed_demo import demo_id


class MatchingTests(TripCase):
    def setUp(self):
        lanes = [
            {
                "origin": str(demo_id("Lahore")),
                "destination": str(demo_id("Faisalabad")),
                "minutes": 120,
                "km": 99,
            }
        ]
        with patch.dict(os.environ, MATCHING_ROUTES=json.dumps(lanes)):
            super().setUp()

    async def check(self, path, token=None, status=200, **kwargs):
        return await self.call(
            token or self.owner,
            "POST",
            self.root + "/ai/matching",
            status,
            {"trip_id": path.split("/")[-1], **kwargs},
        )

    async def test_authorization_and_overlap(self):
        path = await self.plan()
        await self.check(path, self.driver, 403)
        await self.check(path, self.customer, 404)
        stranger, _, _ = await self.transporter(company=True)
        await self.check(path, stranger, 404)
        denied = await self.client.post(
            self.root + "/ai/matching",
            json={"trip_id": path.split("/")[-1]},
            headers={"Idempotency-Key": str(uuid4())},
        )
        self.assertEqual(denied.status_code, 401)
        await self.check(path, status=422, capacity_kg=99999)
        await self.check(str(uuid4()), status=404)
        dispatcher, _ = await self.staff(False)
        result = await self.check(path, dispatcher)
        self.assertEqual(result["reservation_created"], "no")
        self.assertEqual(len(result["candidates"]), 1, result)
        choice = result["candidates"][0]
        self.assertEqual(choice["driver_id"], self.did)
        self.assertEqual(choice["vehicle_id"], self.pair["vehicle_id"])
        self.assertEqual(choice["rank"], 1)
        self.assertNotIn("license", str(result))
        second = await self.plan()
        await self.call(self.owner, "POST", path + "/assignments", 201, self.pair)
        await self.check(path, status=409)
        self.assertFalse((await self.check(second))["candidates"])

    async def test_resource_rules(self):
        self.assertFalse(
            (await self.check(await self.plan(weight_kg="2500.001")))["candidates"]
        )
        path = await self.plan()
        vehicle = self.root + "/vehicles/" + self.pair["vehicle_id"]
        await self.call(self.owner, "PATCH", vehicle, 200, {"status": "maintenance"})
        self.assertFalse((await self.check(path))["candidates"])
        await self.call(self.owner, "PATCH", vehicle, 200, {"status": "available"})
        driver = self.root + "/drivers/" + self.did
        await self.call(self.owner, "PATCH", driver, 200, {"status": "off_duty"})
        self.assertFalse((await self.check(path))["candidates"])
        await self.call(self.owner, "PATCH", driver, 200, {"status": "available"})
        self.assertTrue((await self.check(path))["candidates"])
        with self.engine.begin() as db:
            db.execute(
                text("""
              INSERT INTO dispatch.resource_blocks(company_id,driver_id,window_,reason,status)
              SELECT company_id,:did,window_,'Fictional block','active'
              FROM dispatch.trips WHERE id=:tid
            """),
                {"did": self.did, "tid": path.split("/")[-1]},
            )
        self.assertFalse((await self.check(path))["candidates"])

    async def test_marketplace_and_cancellation(self):
        quote = (await self.post(headers=self.firm)).json()
        booking = await self.call(
            self.customer,
            "POST",
            "offers/" + quote["id"] + "/accept",
            201,
            {
                "load_id": self.load,
                "expected_revision": quote["revision"],
                "expected_price_pkr": quote["price_pkr"],
            },
        )
        trip = await self.call(
            self.owner,
            "POST",
            self.root + "/trips",
            201,
            {**self.window, "booking_id": booking["id"]},
        )
        self.assertTrue((await self.check(trip["id"]))["candidates"])
        await self.call(
            self.customer,
            "POST",
            "bookings/" + booking["id"] + "/cancellation",
            200,
            {"event": "requested", "reason": "Fictional change"},
        )
        await self.check(trip["id"], status=409)
