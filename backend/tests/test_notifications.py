"""Recipient and tenant tests against scratch PostgreSQL only."""

from uuid import uuid4

from sqlalchemy import text
from trip_case import TripCase


class InboxTests(TripCase):
    async def items(self, token, company=False):
        query = "?company_id=" + self.root.split("/")[-1] if company else ""
        return (await self.call(token, "GET", "notifications" + query, 200))["items"]

    async def test_offer_decisions_booking_and_reads(self):
        self.assertEqual((await self.client.get("notifications")).status_code, 401)
        first = (await self.post()).json()
        other, headers, _ = await self.transporter()
        await self.post(headers=headers)
        rows = await self.items(self.customer)
        self.assertEqual([r["event_type"] for r in rows], ["offer.new"] * 2)
        self.assertNotIn(self.body["message"], str(rows))
        self.assertEqual(await self.items(other), [])
        path = "notifications/" + rows[0]["id"] + "/read"
        await self.call(other, "POST", path, 404)
        before = await self.call(
            self.customer, "GET", "notifications/unread-count", 200
        )
        self.assertEqual(before["unread_count"], 2)
        notice = await self.call(self.customer, "POST", path, 200)
        self.assertTrue(notice["read_at"])
        self.assertEqual(notice, await self.call(self.customer, "POST", path, 200))
        self.assertEqual(
            (await self.call(self.customer, "GET", "notifications/unread-count", 200))[
                "unread_count"
            ],
            1,
        )
        self.assertEqual(
            len(
                (
                    await self.call(
                        self.customer, "GET", "notifications?unread=true", 200
                    )
                )["items"]
            ),
            1,
        )
        key = uuid4()
        data = {
            "load_id": self.load,
            "expected_revision": first["revision"],
            "expected_price_pkr": first["price_pkr"],
        }
        for _ in range(2):
            booking = await self.call(
                self.customer,
                "POST",
                "offers/" + first["id"] + "/accept",
                201,
                data,
                key,
            )
        self.assertEqual(
            sorted(r["event_type"] for r in await self.items(self.user)),
            ["booking.confirmed", "offer.accepted"],
        )
        self.assertEqual(
            [r["event_type"] for r in await self.items(other)], ["offer.rejected"]
        )
        path = "bookings/" + booking["id"] + "/cancellation"
        await self.call(
            self.customer,
            "POST",
            path,
            200,
            {"event": "requested", "reason": "Sensitive detail"},
        )
        result = await self.post(
            path, {"event": "approved", "reason": "Fictional approval"}, self.headers
        )
        self.assertEqual(result.status_code, 200, result.text)
        for actor in [self.user, self.customer]:
            items = await self.items(actor)
            self.assertIn(
                "booking.cancellation.approved", [r["event_type"] for r in items]
            )
            self.assertNotIn("Sensitive detail", str(items))

    async def test_assignment_delivery_and_verification(self):
        trip = await self.plan()
        reservation = await self.call(
            self.owner, "POST", trip + "/assignments", 201, self.pair
        )
        self.assertEqual(await self.items(self.driver), [])
        rows = await self.items(self.driver, True)
        self.assertEqual([r["event_type"] for r in rows], ["assignment.reserved"])
        path = "notifications/" + rows[0]["id"] + "/read"
        await self.call(self.owner, "POST", path, 404)
        await self.call(
            self.customer,
            "GET",
            "notifications?company_id=" + self.root.split("/")[-1],
            404,
        )
        await self.call(
            self.driver,
            "POST",
            self.root + "/assignments/" + reservation["id"] + "/acknowledge",
            200,
        )
        for step in ("pickup_started", "picked_up", "in_transit", "delivered"):
            await self.milestone(trip, step)
        with self.engine.begin() as db:
            db.execute(
                text(
                    "UPDATE dispatch.companies SET verification_status='verified' WHERE id=:cid"
                ),
                {"cid": self.root.split("/")[-1]},
            )
        items = await self.items(self.owner, True)
        for event in (
            "assignment.created",
            "trip.in_transit",
            "trip.delivered",
            "verification.verified",
        ):
            self.assertIn(event, [r["event_type"] for r in items])
        self.assertNotIn("Fictional private detail", str(items))
        self.assertEqual(await self.items(self.driver, True), rows)
        await self.call(self.driver, "POST", path, 200)
        with self.engine.begin() as db:
            db.execute(
                text("""UPDATE dispatch.company_members SET status='revoked'
                 WHERE company_id=:cid AND user_id=(SELECT user_id FROM dispatch.drivers WHERE id=:did)"""),
                {"cid": self.root.split("/")[-1], "did": self.did},
            )
        await self.call(self.driver, "POST", path, 404)
        await self.call(
            self.driver,
            "GET",
            "notifications/unread-count?company_id=" + self.root.split("/")[-1],
            404,
        )

    async def test_customer_delivery_privacy(self):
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
        path = self.root + "/trips/" + trip["id"]
        assignment = await self.call(
            self.owner, "POST", path + "/assignments", 201, self.pair
        )
        await self.call(
            self.driver,
            "POST",
            self.root + "/assignments/" + assignment["id"] + "/acknowledge",
            200,
        )
        for step in ("pickup_started", "picked_up", "in_transit", "delivered"):
            await self.milestone(path, step)
        items = await self.items(self.customer)
        events = [item["event_type"] for item in items]
        self.assertEqual(events.count("booking.progress.delivered"), 1)
        self.assertIn("trip.in_transit", events)
        self.assertNotIn("Fictional private detail", str(items))
        self.assertNotIn(self.did, str(items))
        self.assertEqual(await self.items(self.owner), [])
        self.assertIn(
            "booking.confirmed",
            [r["event_type"] for r in await self.items(self.owner, True)],
        )
