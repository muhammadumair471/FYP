"""Fictional dispatch scenarios on disposable PostgreSQL only."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from offer_case import OfferCase

from scripts.seed_demo import demo_id


class TripTests(OfferCase):
    async def test_independent_resource_conflicts(self):
        first, second = await self.plan(), await self.plan()
        url = second + "/assignments"
        _, other_driver = await self.staff(True)
        truck = await self.call(
            self.owner,
            "POST",
            self.root + "/vehicles",
            201,
            {
                "registration": "Fictional-R",
                "category_id": self.job["category_id"],
                "capacity_kg": "2500",
                "city_id": self.job["pickup_id"],
                "available_from": self.job["pickup_date"],
                "available_until": (self.start.date() + timedelta(days=1)).isoformat(),
            },
        )
        await self.call(self.owner, "POST", first + "/assignments", 201, self.pair)
        await self.call(
            self.owner, "POST", url, 409, {**self.pair, "driver_id": other_driver}
        )
        await self.call(
            self.owner, "POST", url, 409, {**self.pair, "vehicle_id": truck["id"]}
        )
        await self.call(
            self.owner,
            "POST",
            url,
            201,
            {**self.pair, "vehicle_id": truck["id"], "driver_id": other_driver},
        )

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.owner, self.firm, vehicle = await self.transporter(company=True)
        self.root = vehicle.split("/vehicles/")[0]
        self.driver, self.did = await self.staff(True)
        self.window = {
            "start_at": self.body["estimated_pickup"],
            "end_at": self.body["estimated_delivery"],
        }
        self.pair = {
            **self.window,
            "driver_id": self.did,
            "vehicle_id": vehicle.split("/")[-1],
        }
        self.job = {
            key: self.payload[key]
            for key in (
                "pickup_id",
                "destination_id",
                "category_id",
                "goods_type",
                "weight_kg",
            )
        }
        self.job.update(pickup_date=self.start.date().isoformat(), revenue_pkr="1.25")

    async def staff(self, driver):
        email, token = await self.account()
        invite = await self.call(
            self.owner,
            "POST",
            self.root + "/members",
            201,
            {"email": email, "is_driver": driver, "is_dispatcher": not driver},
        )
        await self.call(
            token, "POST", self.root + "/members/" + invite["id"] + "/accept", 200
        )
        if not driver:
            return token, None
        result = await self.call(
            self.owner,
            "POST",
            self.root + "/drivers",
            201,
            {"user_id": invite["user_id"], "license_number": "Fake-" + uuid4().hex[:8]},
        )
        return token, result["id"]

    async def plan(self, **kwargs):
        job = await self.call(
            self.owner, "POST", self.root + "/jobs", 201, {**self.job, **kwargs}
        )
        body = {**self.window, "internal_job_id": job["id"]}
        trip = await self.call(self.owner, "POST", self.root + "/trips", 201, body)
        return self.root + "/trips/" + trip["id"]

    async def milestone(self, path, event, expected=201, token=None, seconds=0):
        return await self.call(
            token or self.driver,
            "POST",
            path + "/events",
            expected,
            {
                "event": event,
                "occurred_at": (
                    datetime.now(UTC) + timedelta(seconds=seconds)
                ).isoformat(),
                "notes": "Fictional private detail",
            },
        )

    async def test_roles_and_lifecycle(self):
        path = await self.plan()
        dispatcher, _ = await self.staff(False)
        await self.call(self.driver, "GET", path, 403)
        await self.call(self.customer, "GET", path, 404)
        await self.call(dispatcher, "PATCH", path, 200, self.window)
        key = uuid4()
        reservation = await self.call(
            dispatcher, "POST", path + "/assignments", 201, self.pair, key
        )
        self.assertEqual(
            reservation,
            await self.call(
                dispatcher, "POST", path + "/assignments", 201, self.pair, key
            ),
        )
        mine = await self.call(self.driver, "GET", self.root + "/my-assignments", 200)
        self.assertEqual(mine["items"], [reservation])
        self.assertNotIn("revenue_pkr", reservation)
        other, _ = await self.staff(True)
        ack = self.root + "/assignments/" + reservation["id"] + "/acknowledge"
        await self.call(other, "POST", ack, 404)
        await self.call(self.driver, "POST", ack, 200)
        await self.milestone(path, "delivered", 409)
        await self.milestone(path, "picked_up", 422, seconds=600)
        await self.milestone(path, "picked_up", 404, other)
        driver_path = path.replace("/trips/", "/my-trips/")
        await self.call(other, "GET", driver_path, 404)
        self.assertNotIn(
            "revenue_pkr", await self.call(self.driver, "GET", driver_path, 200)
        )
        await self.milestone(path, "picked_up", 409)
        for event in (
            "delay",
            "pickup_started",
            "issue_reported",
            "picked_up",
            "in_transit",
        ):
            await self.milestone(path, event)
        proof = {"content_type": "image/jpeg", "size_bytes": 123, "sha256": "a" * 64}
        report = {
            "event": "delivered",
            "occurred_at": datetime.now(UTC).isoformat(),
            "proof": proof,
        }
        await self.call(
            self.driver, "POST", path + "/events", 422, {**report, "event": "delay"}
        )
        result = await self.call(self.driver, "POST", path + "/events", 201, report)
        self.assertEqual(result["proof"], proof)
        await self.call(dispatcher, "POST", path + "/close", 409)
        await self.call(dispatcher, "POST", path + "/certify", 403)
        await self.call(self.owner, "POST", path + "/certify", 200)
        self.assertEqual(
            (await self.call(dispatcher, "POST", path + "/close", 200))["status"],
            "closed",
        )
        await self.call(
            self.owner, "POST", path + "/reopen", 200, {"reason": "Fictional review"}
        )
        await self.call(self.owner, "POST", path + "/close", 409)
        history = await self.call(dispatcher, "GET", path + "/events?limit=2", 200)
        self.assertEqual(
            [item["event"] for item in history["items"]], ["planned", "planned"]
        )
        more = await self.call(
            dispatcher, "GET", path + "/events?cursor=" + history["next_cursor"], 200
        )
        self.assertEqual(more["items"][0]["event"], "assigned")

    async def test_race_isolation_and_replacement(self):
        first, second = await self.plan(), await self.plan()

        async def assign(path):
            return await self.client.post(
                path + "/assignments",
                headers={
                    "Authorization": "Bearer " + self.owner,
                    "Idempotency-Key": str(uuid4()),
                },
                json=self.pair,
            )

        results = await asyncio.gather(assign(first), assign(second))
        self.assertEqual(
            sorted(r.status_code for r in results),
            [201, 409],
            [r.text for r in results],
        )
        winner = next(r.json() for r in results if r.status_code == 201)
        path = self.root + "/trips/" + winner["trip_id"]
        _, _, foreign = await self.transporter(company=True)
        change = self.root + "/assignments/" + winner["id"] + "/replacements"
        replacement = {**self.pair, "reason": "Demo"}
        await self.call(
            self.owner,
            "POST",
            change,
            404,
            {**replacement, "vehicle_id": foreign.split("/")[-1]},
        )
        _, did = await self.staff(True)
        await self.call(
            self.owner, "POST", change, 201, {**replacement, "driver_id": did}
        )
        await self.call(self.owner, "POST", change, 409, replacement)
        items = await self.call(
            self.owner,
            "GET",
            self.root + "/trips?driver_id=" + did + "&from=2020-01-01T00:00:00Z",
            200,
        )
        self.assertEqual([row["id"] for row in items["items"]], [winner["trip_id"]])
        await self.call(self.owner, "POST", path + "/cancel", 200, {"reason": "Demo"})
        await self.call(
            self.owner,
            "POST",
            (second if path == first else first) + "/assignments",
            201,
            self.pair,
        )

    async def test_capacity_dates_and_sources(self):
        wrong_type = await self.plan(category_id=str(demo_id("category")))
        await self.call(self.owner, "POST", wrong_type + "/assignments", 422, self.pair)
        standard = await self.plan()
        overnight = {
            **self.window,
            "end_at": (self.start + timedelta(days=1)).isoformat(),
        }
        await self.call(self.owner, "PATCH", standard, 200, overnight)
        await self.call(
            self.owner,
            "POST",
            standard + "/assignments",
            409,
            {**self.pair, **overnight},
        )
        await self.call(self.owner, "PATCH", standard, 200, self.window)
        await self.call(
            self.owner,
            "PATCH",
            self.root + "/drivers/" + self.did,
            200,
            {"status": "off_duty"},
        )
        await self.call(self.owner, "POST", standard + "/assignments", 409, self.pair)
        await self.call(
            self.owner,
            "PATCH",
            self.root + "/drivers/" + self.did,
            200,
            {"status": "available"},
        )
        await self.call(self.owner, "POST", self.root + "/trips", 422, self.window)
        await self.call(
            self.owner, "POST", self.root + "/jobs", 422, {**self.job, "weight_kg": 0}
        )
        path = await self.plan(weight_kg="2500.001")
        await self.call(self.owner, "POST", path + "/assignments", 422, self.pair)
        await self.call(
            self.owner,
            "PATCH",
            path,
            422,
            {
                "start_at": (self.start + timedelta(days=1)).isoformat(),
                "end_at": (self.start + timedelta(days=2)).isoformat(),
            },
        )
        await self.call(
            self.owner,
            "POST",
            path + "/assignments",
            409,
            {**self.pair, "end_at": (self.start + timedelta(hours=3)).isoformat()},
        )

    async def test_booking_projection(self):
        quote = (await self.post(headers=self.firm)).json()
        b = await self.call(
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
        plan = {**self.window, "booking_id": b["id"]}
        other, _, vehicle = await self.transporter(company=True)
        await self.call(
            other, "POST", vehicle.split("/vehicles/")[0] + "/trips", 404, plan
        )
        trip = await self.call(self.owner, "POST", self.root + "/trips", 201, plan)
        path = self.root + "/trips/" + trip["id"]
        await self.call(
            self.owner,
            "POST",
            path + "/cancel",
            409,
            {"reason": "No unilateral cancellation"},
        )
        a = await self.call(self.owner, "POST", path + "/assignments", 201, self.pair)
        await self.call(
            self.driver,
            "POST",
            self.root + "/assignments/" + a["id"] + "/acknowledge",
            200,
        )
        for event in ("pickup_started", "picked_up", "in_transit", "delivered"):
            await self.milestone(path, event)
        url = "bookings/" + b["id"]
        self.assertEqual(
            (await self.call(self.customer, "GET", url, 200))["status"], "delivered"
        )
        self.assertNotIn(
            "Fictional private detail",
            str(await self.call(self.customer, "GET", url + "/events", 200)),
        )
