"""Synthetic company-independent catalog pricing."""

import json
import os
from datetime import date, timedelta
from unittest.mock import patch
from uuid import uuid4

from account_case import AccountCase

from scripts.seed_demo import demo_id


class PriceAPI(AccountCase):
    def setUp(self):
        self.body = {
            "pickup_id": str(demo_id("Lahore")),
            "destination_id": str(demo_id("Faisalabad")),
            "category_id": str(demo_id("category")),
            "pickup_date": str(date.today() + timedelta(days=3)),
            "weight_kg": "500",
            "goods_type": "cartons",
        }
        lanes = [
            {
                "origin": self.body["pickup_id"],
                "destination": self.body["destination_id"],
                "km": 100,
                "minutes": 90,
            }
        ]
        with patch.dict(
            os.environ,
            PRICE_SOURCE="synthetic",
            PRICE_METHOD="baseline",
            PRICE_ARTIFACT="demo.joblib",
            PRICE_SHA256="0" * 64,
            MATCHING_ROUTES=json.dumps(lanes),
        ):
            super().setUp()

    async def test_price(self):
        _, token = await self.account()
        path = "ai/price-estimate"
        self.assertEqual(
            (await self.client.post(path, json=self.body)).status_code, 401
        )
        await self.call(token, "POST", path, 422, {**self.body, "weight_kg": "0"})
        await self.call(token, "POST", path, 422, {**self.body, "amount_pkr": "10"})
        await self.call(
            token, "POST", path, 404, {**self.body, "pickup_id": str(uuid4())}
        )
        with self.assertLogs("app.ai.price_router", level="ERROR"):
            bad = await self.call(token, "POST", path, 200, self.body)
        self.assertEqual(bad["reason"], "artifact_error")
        model = {
            "metadata": {
                "schema": "test",
                "created_at": "demo",
                "source": "synthetic",
                "baseline_pkr_per_km": 0.1,
                "width_pkr": {"baseline": 2},
                "warning": "Synthetic only",
            },
            "bounds": {},
            "levels": {},
        }
        with patch("app.ai.price_router.load", return_value=model):
            result = await self.call(token, "POST", path, 200, self.body)
            self.assertEqual(result["amount_pkr"], "10.00")
            self.assertEqual(result["source"], "synthetic")
            rev = {
                **self.body,
                "pickup_id": self.body["destination_id"],
                "destination_id": self.body["pickup_id"],
            }
            unavailable = await self.call(token, "POST", path, 200, rev)
            self.assertEqual(unavailable["reason"], "distance_unavailable")
            self.assertNotIn("amount_pkr", unavailable)
