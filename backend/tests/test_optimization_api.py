"""Scratch PostgreSQL only. Fictional contracts and costs."""

import json
import os
from unittest.mock import patch
from uuid import uuid4

from trip_case import TripCase

from scripts.seed_demo import demo_id


class OptimizationAPI(TripCase):
    def setUp(self):
        lane = {
            "origin": str(demo_id("Lahore")),
            "destination": str(demo_id("Faisalabad")),
            "minutes": 120,
        }
        with patch.dict(os.environ, MATCHING_ROUTES=json.dumps([lane])):
            super().setUp()

    async def test_owner_only_projection(self):
        trip = await self.plan()
        path = self.root + "/ai/optimize"
        option = {
            "trip_id": trip.split("/")[-1],
            "vehicle_id": self.pair["vehicle_id"],
            "driver_id": self.did,
            "costs_pkr": {
                "fuel": "0.10",
                "driver": "0.20",
                "maintenance": "0.10",
                "tolls": "0.10",
                "other": "0.00",
            },
        }
        body = {"candidates": [option]}
        dispatcher, _ = await self.staff(False)
        for actor, status in [
            (self.driver, 403),
            (dispatcher, 403),
            (self.customer, 404),
        ]:
            await self.call(actor, "POST", path, status, body)
        result = await self.call(self.owner, "POST", path, 200, body)
        self.assertEqual(result["expected_profit_pkr"], "0.75")
        self.assertEqual(result["selected"][0]["revenue_pkr"], "1.25")
        await self.call(
            self.owner,
            "POST",
            path,
            422,
            {"candidates": [{**option, "revenue_pkr": "99"}]},
        )
        await self.call(
            self.owner,
            "POST",
            path,
            404,
            {"candidates": [{**option, "trip_id": str(uuid4())}]},
        )
        other, _, vehicle = await self.transporter(company=True)
        await self.call(other, "POST", path, 404, body)
        foreign = {**option, "vehicle_id": vehicle.split("/")[-1]}
        self.assertFalse(
            (await self.call(self.owner, "POST", path, 200, {"candidates": [foreign]}))[
                "selected"
            ]
        )
        await self.call(self.owner, "POST", trip + "/assignments", 201, self.pair)
        self.assertFalse(
            (await self.call(self.owner, "POST", path, 200, body))["selected"]
        )
