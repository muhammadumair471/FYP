"""Fictional prices and identities. These values are not freight rates."""

import asyncio
from uuid import uuid4

from offer_case import OfferCase
from sqlalchemy import text

from scripts.seed_demo import demo_id


class OfferTests(OfferCase):
    async def test_browse_and_quote_without_vehicle(self):
        _, user = await self.account()
        profile = await self.call(
            user, "POST", "users/me/roles", 200, {"role": "transporter"}
        )
        headers = {
            "Authorization": "Bearer " + user,
            "X-Carrier-Id": profile["personal_carrier_id"],
        }
        response = await self.client.get(
            "loads",
            headers=headers,
            params={"category_id": self.payload["category_id"]},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual([r["id"] for r in response.json()["items"]], [self.load])
        self.assertEqual((await self.post(headers=headers)).status_code, 201)
        offers = await self.call(self.customer, "GET", self.path, 200)
        self.assertEqual(offers["items"][0]["price_pkr"], self.body["price_pkr"])
        self.assertEqual((await self.post()).status_code, 201)

    async def test_demo_shipments_are_not_marketplace_inventory(self):
        for key in ("load-0", "load-1"):
            path = "loads/" + str(demo_id(key))
            detail = await self.client.get("marketplace/" + path, headers=self.headers)
            self.assertEqual(detail.status_code, 404)
            self.assertEqual((await self.post(path + "/offers")).status_code, 404)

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
        self.assertEqual((await self.post()).status_code, 201)
        await self.call(
            self.user,
            "PATCH",
            self.vehicle,
            200,
            {"capacity_kg": "2500", "status": "unavailable"},
        )
        self.assertEqual(
            (await self.post("loads/" + await self.publish() + "/offers")).status_code,
            201,
        )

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
            body={
                **self.body,
                "price_pkr": "1.10",
                "message": "Demo quote demo@example.com",
            },
            headers=headers,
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
        self.assertEqual(page["items"][0]["verification_status"], "pending")
        self.assertEqual(page["items"][0]["message"], "Demo quote [contact hidden]")
        next_page = await self.call(
            self.customer,
            "GET",
            self.path + "?status=submitted&cursor=" + page["next_cursor"],
            200,
        )
        self.assertEqual(next_page["items"][0]["price_pkr"], "1.25")
        self.assertIsNone(next_page["items"][0]["verification_status"])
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
        heavy = await self.publish(weight_kg="2500.001")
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
        third = await search(cursor=second.json()["next_cursor"])
        self.assertEqual(third.json()["items"][0]["id"], heavy)
        self.assertIsNone(third.json()["next_cursor"])
        self.assertEqual(
            (await self.post("loads/" + heavy + "/offers")).status_code, 201
        )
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
            (await search(sort="weight_desc")).json()["items"][0]["id"], heavy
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
