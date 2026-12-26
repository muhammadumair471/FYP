"""Fictional prices and identities. These values are not freight rates."""

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from account_case import AccountCase
from sqlalchemy import text

from scripts.seed_demo import demo_id


class OfferTests(AccountCase):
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
        self.start = datetime.now(timezone(timedelta(hours=5))) + timedelta(days=9)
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

    async def test_permissions_and_capacity(self):
        denied = await self.post(
            headers={**self.headers, "Authorization": "Bearer " + self.customer}
        )
        self.assertEqual(denied.status_code, 403)
        forged = await self.post(
            headers={**self.headers, "X-Carrier-Id": str(demo_id("carrier-a"))}
        )
        self.assertEqual(forged.status_code, 403)
        _, mine, _ = await self.transporter(user=self.customer)
        self.assertEqual((await self.post(headers=mine)).status_code, 403)
        await self.call(self.user, "PATCH", self.vehicle, 200, {"capacity_kg": "2000"})
        self.assertEqual((await self.post()).status_code, 403)
        await self.call(
            self.user,
            "PATCH",
            self.vehicle,
            200,
            {"capacity_kg": "2500", "status": "unavailable"},
        )
        self.assertEqual((await self.post()).status_code, 403)

    async def test_invalid_amount_currency_and_estimates(self):
        for value in [
            0,
            -1,
            True,
            "NaN",
            "Infinity",
            "1.005",
            "1e3",
            "100000000000000",
        ]:
            result = await self.post(body={**self.body, "price_pkr": value})
            self.assertEqual(result.status_code, 422, result.text)
        for override in (
            {"currency": "USD"},
            {"status": "accepted"},
            {"estimated_pickup": self.payload["pickup_end"]},
            {"estimated_delivery": self.body["estimated_pickup"]},
            {"estimated_delivery": "2030-01-01T12:00:00"},
        ):
            r = await self.post(body={**self.body, **override})
            self.assertEqual(r.status_code, 422, r.text)

    async def test_concurrent_duplicates_and_idempotency(self):
        results = await asyncio.gather(self.post(), self.post())
        self.assertEqual(
            sorted(r.status_code for r in results),
            [201, 409],
            [r.text for r in results],
        )
        rows = await self.call(self.customer, "GET", self.path, 200)
        self.assertEqual(len(rows["items"]), 1)
        new = "loads/" + await self.publish() + "/offers"
        key = uuid4()
        first = await self.post(new, retry=key)
        again = await self.post(new, retry=key)
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(first.json(), again.json())
        self.assertEqual(
            (
                await self.post(new, {**self.body, "price_pkr": "2.00"}, retry=key)
            ).status_code,
            409,
        )

    async def test_closed_load_and_revisions(self):
        response = await self.post()
        self.assertEqual(response.status_code, 201, response.text)
        original = "offers/" + response.json()["id"]
        revision = {**self.body, "price_pkr": "2.50", "expected_revision": 1}
        changed = await self.post(original + "/revisions", revision)
        self.assertEqual(changed.status_code, 201, changed.text)
        self.assertEqual(changed.json()["revision"], 2)
        self.assertEqual(
            (await self.post(original + "/revisions", revision)).status_code, 409
        )
        self.assertEqual(
            (await self.call(self.customer, "GET", original, 200))["status"],
            "superseded",
        )
        current = "offers/" + changed.json()["id"]
        withdrawn = await self.client.post(
            current + "/withdraw",
            headers={**self.headers, "Idempotency-Key": str(uuid4())},
        )
        self.assertEqual(withdrawn.status_code, 200, withdrawn.text)
        self.assertEqual(withdrawn.json()["status"], "withdrawn")
        later = await self.post()
        self.assertEqual(later.json()["revision"], 3)
        await self.call(
            self.customer,
            "POST",
            "loads/" + self.load + "/cancel",
            200,
            {"reason": "Fictional cancellation"},
        )
        self.assertEqual((await self.post()).status_code, 409)
        self.assertEqual(
            (
                await self.call(
                    self.customer, "GET", "offers/" + later.json()["id"], 200
                )
            )["status"],
            "cancelled",
        )

    async def test_customer_only_comparison_and_company_authority(self):
        first = await self.post()
        self.assertEqual(first.status_code, 201, first.text)
        other, headers, vehicle = await self.transporter(company=True)
        second = await self.post(
            body={**self.body, "price_pkr": "1.10"}, headers=headers
        )
        self.assertEqual(second.status_code, 201, second.text)
        await self.call(other, "GET", self.path, 404)
        rival = "offers/" + first.json()["id"]
        self.assertEqual(
            (await self.client.get(rival, headers=headers)).status_code, 404
        )
        own = await self.client.get("offers?load_id=" + self.load, headers=headers)
        self.assertEqual([x["id"] for x in own.json()["items"]], [second.json()["id"]])
        page = await self.call(
            self.customer, "GET", self.path + "?limit=1&status=submitted", 200
        )
        self.assertEqual(page["items"][0]["price_pkr"], "1.10")
        next_page = await self.call(
            self.customer,
            "GET",
            self.path + "?status=submitted&cursor=" + page["next_cursor"],
            200,
        )
        self.assertEqual(next_page["items"][0]["price_pkr"], "1.25")
        await self.call(
            self.customer,
            "GET",
            self.path
            + "?status=submitted&sort=price_desc&cursor="
            + page["next_cursor"],
            400,
        )
        roster = vehicle.split("/vehicles")[0] + "/members"
        member = (await self.call(other, "GET", roster, 200))["items"][0]
        await self.call(
            other,
            "PATCH",
            roster + "/" + member["id"],
            200,
            {
                "is_owner": True,
                "is_driver": False,
                "is_dispatcher": False,
                "can_bid": False,
            },
        )
        self.assertEqual(
            (await self.client.get("offers", headers=headers)).status_code, 403
        )
        self.assertEqual((await self.post(headers=headers)).status_code, 403)

    async def test_discovery_filters_and_sort(self):
        light = await self.publish(weight_kg="1200")
        await self.publish(weight_kg="2500.001")
        filters = {
            k: self.payload[k] for k in ("pickup_id", "destination_id", "category_id")
        }
        filters.update(
            pickup_date=self.start.date().isoformat(),
            min_weight_kg="1200",
            max_weight_kg="3000",
            sort="weight_asc",
            limit=1,
        )

        async def search(**changes):
            return await self.client.get(
                "loads", headers=self.headers, params={**filters, **changes}
            )

        first = await search()
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()["items"][0]["id"], light)
        cursor = first.json()["next_cursor"]
        second = await search(cursor=cursor)
        self.assertEqual(second.json()["items"][0]["id"], self.load)
        self.assertIsNone(second.json()["next_cursor"])
        tied = await self.publish(weight_kg="1200")
        first_tie = (await search(max_weight_kg="1200")).json()
        second_tie = (
            await search(max_weight_kg="1200", cursor=first_tie["next_cursor"])
        ).json()
        self.assertEqual(
            [first_tie["items"][0]["id"], second_tie["items"][0]["id"]],
            sorted([light, tied]),
        )
        self.assertIsNone(second_tie["next_cursor"])
        self.assertEqual(
            (await search(cursor=cursor, sort="weight_desc")).status_code, 400
        )
        self.assertEqual((await search(min_weight_kg="4000")).status_code, 422)
        self.assertEqual(
            (await search(destination_id=str(uuid4()))).json()["items"], []
        )
        self.assertEqual(
            (await search(sort="weight_desc")).json()["items"][0]["id"], self.load
        )

    async def test_expired_load_rejects_offer(self):
        with self.engine.begin() as db:
            db.execute(
                text("""UPDATE dispatch.loads SET pickup_start=now()-interval '2 days',
              pickup_end=now()-interval '1 day',
              pickup_date=(now() AT TIME ZONE 'Asia/Karachi' - interval '2 days')::date
              WHERE id=:id"""),
                {"id": self.load},
            )
        self.assertEqual((await self.post()).status_code, 409)
