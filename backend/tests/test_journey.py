"""Fictional amounts only. Follow a single marketplace booking to fleet close."""

from datetime import UTC, datetime

from trip_case import TripCase


class DispatchJourney(TripCase):
    async def test_registered_capacity_boundary(self):
        # Same category and schedule. A failed attempt must leave both resources free.
        heavy = await self.plan(weight_kg="2500.001")
        exact = await self.plan(weight_kg="2500.000")
        await self.call(self.owner, "POST", heavy + "/assignments", 422, self.pair)
        await self.call(self.owner, "POST", exact + "/assignments", 201, self.pair)

    async def test_marketplace_to_final_profit(self):
        dispatcher, _ = await self.staff(False)
        response = await self.post(headers=self.firm)
        self.assertEqual(response.status_code, 201, response.text)
        offer = response.json()
        offers = await self.call(self.customer, "GET", self.path, 200)
        self.assertEqual([row["id"] for row in offers["items"]], [offer["id"]])
        booking = await self.call(
            self.customer,
            "POST",
            f"offers/{offer['id']}/accept",
            201,
            {
                "load_id": self.load,
                "expected_revision": offer["revision"],
                "expected_price_pkr": offer["price_pkr"],
            },
        )
        self.assertEqual(booking["payment_mode"], "offline_direct")
        self.assertEqual(booking["status"], "confirmed")
        trips = self.root + "/trips"
        trip = await self.call(
            dispatcher, "POST", trips, 201, {**self.window, "booking_id": booking["id"]}
        )
        path = trips + "/" + trip["id"]
        assignment = await self.call(
            dispatcher, "POST", path + "/assignments", 201, self.pair
        )
        await self.call(
            self.driver,
            "POST",
            self.root + "/assignments/" + assignment["id"] + "/acknowledge",
            200,
        )
        for event in ("pickup_started", "picked_up", "in_transit", "delivered"):
            await self.milestone(path, event)
            if event in ("in_transit", "delivered"):
                public = await self.call(
                    self.customer, "GET", "bookings/" + booking["id"], 200
                )
                self.assertEqual(public["status"], event)
                self.assertNotIn("driver_id", public)
        profit = path + "/profit"
        await self.call(self.customer, "GET", profit, 404)
        empty = await self.call(self.owner, "GET", profit, 200)
        self.assertEqual(empty["source"], "booking")
        self.assertEqual(empty["revenue_pkr"], offer["price_pkr"])
        self.assertIsNone(empty["net_profit_pkr"])
        for kind, amount in (("fuel", "0.30"), ("tolls", "0.05")):
            cost = await self.call(
                dispatcher,
                "POST",
                path + "/expenses",
                201,
                {
                    "kind": kind,
                    "amount_pkr": amount,
                    "incurred_on": datetime.now(UTC).date().isoformat(),
                    "notes": "Fictional journey",
                },
            )
            await self.call(
                self.owner,
                "POST",
                self.root + "/expenses/" + cost["id"] + "/decision",
                200,
                {"decision": "approved", "reason": "Fictional review"},
            )
        for action in ("/certify", "/close"):
            await self.call(self.owner, "POST", path + action, 200)
        result = await self.call(self.owner, "GET", profit, 200)
        self.assertEqual(result["status"], "final")
        self.assertEqual(result["expenses_pkr"], "0.35")
        self.assertEqual(result["net_profit_pkr"], "0.90")
        self.assertEqual(result["margin_percent"], "72.00")
