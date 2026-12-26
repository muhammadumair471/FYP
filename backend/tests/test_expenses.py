"""All amounts, identities and receipt hashes here are fictional."""

import asyncio
import csv
from datetime import date, timedelta
from io import StringIO
from uuid import uuid4

from trip_case import TripCase


class ExpenseTests(TripCase):
    async def test_category_rollup_and_margin_rounding(self):
        self.trip = await self.plan(revenue_pkr="32.00")
        for kind in (
            "driver",
            "maintenance",
            "handling",
            "lodging",
            "empty_return",
            "other",
            "driver",
        ):
            await self.submit(kind=kind, amount_pkr="0.01")
        await self.submit(kind="driver", amount_pkr="0.05")
        report = await self.profit()
        self.assertEqual(report["breakdown_pkr"]["driver"], "0.07")
        self.assertEqual(report["expenses_pkr"], "0.12")
        self.assertEqual(report["net_profit_pkr"], "31.88")
        self.assertEqual(report["margin_percent"], "99.63")
        self.assertIn("pending_review", report["warnings"])

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.trip = await self.plan(revenue_pkr="100.00")
        self.cost = {
            "kind": "fuel",
            "amount_pkr": "20.10",
            "incurred_on": "2025-01-02",
            "notes": "Fictional amount",
        }
        self.receipt = {
            "sha256": "a" * 64,
            "size_bytes": 123,
            "content_type": "application/pdf",
        }
        self.url = self.root + "/expenses/"

    async def submit(self, **changes):
        return await self.call(
            self.owner, "POST", self.trip + "/expenses", 201, {**self.cost, **changes}
        )

    async def approve(self, row, decision="approved"):
        return await self.call(
            self.owner,
            "POST",
            self.url + row["id"] + "/decision",
            200,
            {"decision": decision, "reason": "Demo review"},
        )

    async def profit(self):
        return await self.call(self.owner, "GET", self.trip + "/profit", 200)

    async def deliver(self):
        a = await self.call(
            self.owner, "POST", self.trip + "/assignments", 201, self.pair
        )
        await self.call(
            self.driver,
            "POST",
            self.root + "/assignments/" + a["id"] + "/acknowledge",
            200,
        )
        for step in ("pickup_started", "picked_up", "in_transit", "delivered"):
            await self.milestone(self.trip, step)

    async def test_edits_profit_and_closure(self):
        empty = await self.profit()
        self.assertIsNone(empty["net_profit_pkr"])
        self.assertIn("no_costs_recorded", empty["warnings"])
        fuel = await self.submit(receipt=self.receipt)
        await self.approve(fuel)
        toll = await self.submit(kind="tolls", amount_pkr="2.35")
        await self.approve(await self.submit(kind="other"), "rejected")
        p = await self.profit()
        self.assertEqual(p["expenses_pkr"], "22.45")
        self.assertEqual(p["net_profit_pkr"], "77.55")
        self.assertEqual(p["margin_percent"], "77.55")
        self.assertEqual(p["status"], "incomplete")
        self.assertEqual(p["breakdown_pkr"], {"fuel": "20.10", "tolls": "2.35"})
        await self.deliver()
        await self.call(self.owner, "POST", self.trip + "/certify", 409)
        await self.approve(toll)
        await self.call(self.owner, "POST", self.trip + "/certify", 200)
        edit = {**self.cost, "amount_pkr": "120.11", "reason": "Fictional correction"}
        path = self.url + fuel["id"]
        revised = await self.call(self.owner, "POST", path + "/corrections", 201, edit)
        self.assertEqual(revised["receipt"], self.receipt)
        self.assertEqual(revised["replaces_id"], fuel["id"])
        await self.call(self.owner, "POST", path + "/corrections", 409, edit)
        old = await self.call(self.owner, "GET", path, 200)
        self.assertEqual(old["status"], "superseded")
        self.assertEqual(old["superseded_status"], "approved")
        self.assertEqual(old["decision_reason"], "Demo review")
        p = await self.profit()
        self.assertIsNone(p["certified_at"])
        self.assertEqual(p["net_profit_pkr"], "-22.46")
        await self.approve(revised)
        fleet = self.root + "/fleet/profit?driver_id=" + self.did + "&from=2020-01-01"
        self.assertEqual(
            (await self.call(self.owner, "GET", fleet, 200))["incomplete_count"], 1
        )
        await self.call(self.owner, "POST", self.trip + "/certify", 200)
        await self.call(self.owner, "POST", self.trip + "/close", 200)
        self.assertEqual((await self.profit())["status"], "final")
        report = await self.call(self.owner, "GET", fleet, 200)
        self.assertEqual(report["profit_pkr"], "-22.46")
        self.assertEqual(report["revenue_pkr"], "100.00")
        await self.call(self.owner, "POST", self.trip + "/expenses", 409, self.cost)

    async def test_receipt_race_rollback_and_tenant_boundary(self):
        body = {**self.cost, "receipt": self.receipt}
        second = await self.plan()

        async def send(path):
            return await self.client.post(
                path + "/expenses",
                headers={
                    "Authorization": "Bearer " + self.owner,
                    "Idempotency-Key": str(uuid4()),
                },
                json=body,
            )

        replies = await asyncio.gather(send(self.trip), send(second))
        self.assertEqual(sorted(r.status_code for r in replies), [201, 409])
        row = next(r.json() for r in replies if r.status_code == 201)
        key = uuid4()
        unique = {**self.cost, "kind": "lodging"}
        lodging = await self.call(
            self.owner, "POST", self.trip + "/expenses", 201, unique, key
        )
        self.assertEqual(
            lodging,
            await self.call(
                self.owner, "POST", self.trip + "/expenses", 201, unique, key
            ),
        )
        await self.call(
            self.owner,
            "POST",
            self.url + lodging["id"] + "/corrections",
            409,
            {**body, "reason": "Duplicate"},
        )
        self.assertEqual(
            (await self.call(self.owner, "GET", self.url + lodging["id"], 200))[
                "status"
            ],
            "pending",
        )
        other, _, vehicle = await self.transporter(company=True)
        foreign = vehicle.split("/vehicles/")[0]
        await self.call(other, "GET", self.trip + "/profit", 404)
        await self.call(other, "GET", foreign + "/expenses/" + row["id"], 404)
        await self.call(
            other,
            "POST",
            self.trip.replace(self.root, foreign) + "/expenses",
            404,
            body,
        )
        self.root, self.owner = foreign, other
        await self.call(other, "POST", (await self.plan()) + "/expenses", 201, body)

    async def test_driver_scope_and_filters(self):
        await self.call(self.driver, "POST", self.trip + "/expenses", 404, self.cost)
        await self.deliver()
        private = await self.submit()
        driver = await self.call(
            self.driver, "POST", self.trip + "/expenses", 201, self.cost
        )
        self.assertNotEqual(driver["submitted_by"], private["submitted_by"])
        await self.call(self.driver, "GET", self.url + private["id"], 404)
        await self.call(self.driver, "GET", self.trip + "/profit", 403)
        await self.call(
            self.driver,
            "POST",
            self.url + driver["id"] + "/decision",
            403,
            {"decision": "approved", "reason": "Demo"},
        )
        page = await self.call(
            self.driver,
            "GET",
            self.root + "/expenses?kind=fuel&from=2025-01-02&to=2025-01-02",
            200,
        )
        self.assertEqual(page["items"], [driver])
        dispatcher, _ = await self.staff(False)
        await self.call(dispatcher, "GET", self.root + "/fleet/profit", 403)
        await self.call(dispatcher, "GET", self.url + private["id"], 200)

    async def test_validation_unknown_revenue_and_zero(self):
        for changes in (
            {"amount_pkr": "0"},
            {"amount_pkr": "1.001"},
            {"incurred_on": (date.today() + timedelta(days=3)).isoformat()},
            {"receipt": {**self.receipt, "path": "private"}},
        ):
            await self.call(
                self.owner,
                "POST",
                self.trip + "/expenses",
                422,
                {**self.cost, **changes},
            )
        self.trip = await self.plan(revenue_pkr=None)
        await self.submit()
        p = await self.profit()
        self.assertIsNone(p["net_profit_pkr"])
        self.assertIn("missing_revenue", p["warnings"])
        self.trip = await self.plan(revenue_pkr="0")
        await self.submit()
        p = await self.profit()
        self.assertIsNone(p["margin_percent"])
        self.assertEqual(p["net_profit_pkr"], "-20.10")

    async def test_booking_revenue_and_certified_zero(self):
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
        trip = await self.call(
            self.owner,
            "POST",
            self.root + "/trips",
            201,
            {**self.window, "booking_id": b["id"]},
        )
        self.trip = self.root + "/trips/" + trip["id"]
        await self.deliver()
        await self.call(self.owner, "POST", self.trip + "/certify", 200)
        p = await self.profit()
        self.assertEqual(p["source"], "booking")
        self.assertEqual(p["net_profit_pkr"], b["agreed_pkr"])
        self.assertEqual(p["expenses_pkr"], "0.00")
        self.assertEqual(p["margin_percent"], "100.00")
        await self.call(self.customer, "GET", self.trip + "/profit", 404)

    async def test_final_csv_scope_and_filters(self):
        url = self.root + "/fleet/profit.csv"

        async def export(query=""):
            r = await self.client.get(
                url + query, headers={"Authorization": "Bearer " + self.owner}
            )
            self.assertEqual(r.status_code, 200)
            self.assertIn("text/csv", r.headers["content-type"])
            self.assertIn("no-store", r.headers["cache-control"])
            return list(csv.DictReader(StringIO(r.text)))

        await self.approve(await self.submit())
        await self.deliver()
        self.assertEqual(await export(), [])
        for action in ("/certify", "/close"):
            await self.call(self.owner, "POST", self.trip + action, 200)
        rows = await export("?driver_id=" + self.did)
        self.assertEqual(len(rows), 1)
        day = rows[0]["delivered_pkt"]
        self.assertEqual(
            rows,
            [
                {
                    "company_id": self.root.split("/")[-1],
                    "trip_id": self.trip.split("/")[-1],
                    "delivered_pkt": day,
                    "revenue_pkr": "100.00",
                    "approved_expenses_pkr": "20.10",
                    "net_profit_pkr": "79.90",
                }
            ],
        )
        self.assertEqual(await export("?from=" + day + "&to=" + day), rows)
        self.assertEqual(await export("?to=2000-01-01"), [])
        await self.call(self.owner, "GET", url + "?from=2031-01-01&to=2030-01-01", 422)
        dispatcher, _ = await self.staff(False)
        other, _, _ = await self.transporter(company=True)
        for actor, code in (
            (dispatcher, 403),
            (self.driver, 403),
            (other, 404),
            (self.customer, 404),
        ):
            await self.call(actor, "GET", url, code)
