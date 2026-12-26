"""Fictional prices and identities. These values are not freight rates."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from account_case import AccountCase
from sqlalchemy import text

from scripts.seed_demo import demo_id


class OfferCase(AccountCase):
    async def asyncSetUp(self):
        _, self.customer = await self.account()
        # Each test publishes public loads. Keep discovery independent of earlier
        # tests by using a different configurable category for each scenario.
        with self.engine.begin() as db:
            category = db.scalar(
                text(
                    "INSERT INTO dispatch.vehicle_categories(label,status) VALUES(:label,'active') RETURNING id"
                ),
                {"label": f"Fictional {uuid4()}"},
            )
        self.start = datetime.now(timezone(timedelta(hours=5))).replace(
            hour=9, minute=0, second=0, microsecond=0
        ) + timedelta(days=9)
        self.payload = {
            "pickup_id": str(demo_id("Lahore")),
            "destination_id": str(demo_id("Faisalabad")),
            "pickup_address": "Fictional private pickup",
            "destination_address": "Fictional private delivery",
            "pickup_start": self.start.isoformat(),
            "pickup_end": (self.start + timedelta(hours=3)).isoformat(),
            "goods_category": "textiles",
            "goods_type": "Fictional cartons",
            "weight_kg": "2000.125",
            "category_id": str(category),
        }
        self.load = await self.publish()
        self.path = "loads/" + self.load + "/offers"
        self.body = {
            "price_pkr": "1.25",
            "currency": "PKR",
            "message": "Fictional test offer only",
            "estimated_pickup": (self.start + timedelta(minutes=30)).isoformat(),
            "estimated_delivery": (self.start + timedelta(hours=8)).isoformat(),
        }
        self.user, self.headers, self.vehicle = await self.transporter()

    async def publish(self, **changes):
        draft = await self.call(
            self.customer, "POST", "loads", 201, {**self.payload, **changes}
        )
        await self.call(self.customer, "POST", "loads/" + draft["id"] + "/publish", 200)
        return draft["id"]

    async def transporter(self, company=False, user=None):
        if not user:
            _, user = await self.account()
        profile = await self.call(
            user, "POST", "users/me/roles", 200, {"role": "transporter"}
        )
        carrier = profile["personal_carrier_id"]
        path = "users/me/vehicles"
        if company:
            firm = await self.call(
                user, "POST", "companies", 201, {"name": "Fictional company"}
            )
            carrier = firm["carrier_id"]
            path = "companies/" + firm["id"] + "/vehicles"
        vehicle = await self.call(
            user,
            "POST",
            path,
            201,
            {
                "registration": "Fictional-Q",
                "category_id": self.payload["category_id"],
                "city_id": self.payload["pickup_id"],
                "capacity_kg": "2500",
                "available_from": self.start.date().isoformat(),
                "available_until": (self.start.date() + timedelta(days=1)).isoformat(),
            },
        )
        return (
            user,
            {"Authorization": "Bearer " + user, "X-Carrier-Id": carrier},
            path + "/" + vehicle["id"],
        )

    async def post(self, path=None, body=None, headers=None, retry=None):
        return await self.client.post(
            path or self.path,
            headers={
                **(headers or self.headers),
                "Idempotency-Key": str(retry or uuid4()),
            },
            json=self.body if body is None else body,
        )
