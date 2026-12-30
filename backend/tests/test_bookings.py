"""Booking races and party permissions on fictional PostgreSQL data."""

import asyncio
from datetime import timedelta
from uuid import uuid4

from offer_case import OfferCase
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core.config import Settings
from app.database.session import get_engine


class BookingTests(OfferCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        response = await self.post()
        self.assertEqual(response.status_code, 201, response.text)
        self.offer = response.json()
        self.owner = {"Authorization": "Bearer " + self.customer}
        self.schedule = {
            "vehicle_id": self.vehicle.split("/")[-1],
            "start_at": self.body["estimated_pickup"],
            "end_at": (self.start + timedelta(hours=6)).isoformat(),
        }

    async def accept(self, offer=None, retry=None, headers=None, **changes):
        offer = offer or self.offer
        return await self.post(
            "offers/" + offer["id"] + "/accept",
            {
                "load_id": offer["load_id"],
                "expected_price_pkr": offer["price_pkr"],
                "expected_revision": offer["revision"],
                **changes,
            },
            headers or self.owner,
            retry,
        )

    async def confirm(self):
        result = await self.accept()
        self.assertEqual(result.status_code, 201, result.text)
        return "bookings/" + result.json()["id"]

    async def test_failed_audit_rolls_back_acceptance(self):
        engine = get_engine(Settings().database_url)

        def fail_write(conn, cursor, statement, parameters, context, executemany):
            if "dispatch_auth.record_result" in statement:
                raise OperationalError("fictional failure", {}, Exception())

        event.listen(engine, "before_cursor_execute", fail_write)
        try:
            self.assertEqual((await self.accept()).status_code, 503)
        finally:
            event.remove(engine, "before_cursor_execute", fail_write)
        with self.engine.connect() as db:
            self.assertEqual(
                db.scalar(
                    text("SELECT status FROM dispatch.offers WHERE id=:id"),
                    {"id": self.offer["id"]},
                ),
                "submitted",
            )
            self.assertEqual(
                db.scalar(
                    text("SELECT count(*) FROM dispatch.bookings WHERE load_id=:id"),
                    {"id": self.load},
                ),
                0,
            )
        await self.confirm()

    async def test_overlap_keeps_second_booking_confirmed(self):
        other = await self.publish()
        quote = (await self.post("loads/" + other + "/offers")).json()
        first = await self.confirm()
        second = "bookings/" + (await self.accept(quote)).json()["id"]
        self.assertEqual(
            (await self.post(first + "/personal-service", self.schedule)).status_code,
            200,
        )
        self.assertEqual(
            (await self.post(second + "/personal-service", self.schedule)).status_code,
            409,
        )
        self.assertEqual(
            (await self.call(self.customer, "GET", second, 200))["status"], "confirmed"
        )

    async def test_company_milestone_and_cancellation(self):
        token, headers, vehicle = await self.transporter(company=True)
        quote = (await self.post(headers=headers)).json()
        booking = (await self.accept(quote)).json()
        path = "bookings/" + booking["id"]
        self.assertEqual(
            (
                await self.post(path + "/personal-service", self.schedule, headers)
            ).status_code,
            403,
        )
        actor = (await self.call(token, "GET", "users/me", 200))["id"]
        with self.engine.begin() as db:
            db.execute(
                text("SELECT set_config('dispatch.user_id',:uid,true)"), {"uid": actor}
            )
            trip = db.scalar(
                text("""INSERT INTO dispatch.trips(company_id,booking_id,carrier_id,window_,status)
                VALUES(:cid,:bid,:carrier,tstzrange(:start,:end,'[)'),'assigned') RETURNING id"""),
                {
                    "cid": vehicle.split("/")[1],
                    "bid": booking["id"],
                    "carrier": headers["X-Carrier-Id"],
                    "start": self.start,
                    "end": self.start + timedelta(hours=6),
                },
            )
        self.assertEqual(
            (await self.call(self.customer, "GET", path, 200))["status"], "scheduled"
        )
        await self.call(
            self.customer,
            "POST",
            path + "/cancellation",
            200,
            {"event": "requested", "reason": "Demo"},
        )
        result = await self.post(
            path + "/cancellation", {"event": "approved", "reason": "Demo"}, headers
        )
        self.assertEqual(result.json()["status"], "cancelled")
        with self.engine.connect() as db:
            self.assertEqual(
                db.scalar(
                    text("SELECT status FROM dispatch.trips WHERE id=:tid"),
                    {"tid": trip},
                ),
                "cancelled",
            )

    async def test_competing_acceptance(self):
        _, other, _ = await self.transporter(company=True)
        rival = (await self.post(headers=other)).json()
        responses = await asyncio.gather(self.accept(), self.accept(rival))
        self.assertEqual(
            sorted(r.status_code for r in responses),
            [201, 409],
            [r.text for r in responses],
        )
        winner = next(r.json() for r in responses if r.status_code == 201)
        self.assertEqual(
            next(r.json()["error"]["code"] for r in responses if r.status_code == 409),
            "LOAD_ALREADY_BOOKED",
        )
        self.assertEqual(winner["payment_mode"], "offline_direct")
        self.assertEqual(winner["arrangement"], "unarranged")
        self.assertEqual(winner["status"], "confirmed")
        self.assertNotIn("pickup_address", winner["terms"])
        for headers, quote in ((self.headers, self.offer), (other, rival)):
            result = await self.client.get("bookings/" + winner["id"], headers=headers)
            self.assertEqual(
                result.status_code, 200 if quote["id"] == winner["offer_id"] else 404
            )
        with self.engine.connect() as db:
            args = {"lid": self.load}
            self.assertEqual(
                db.scalar(
                    text("SELECT count(*) FROM dispatch.bookings WHERE load_id=:lid"),
                    args,
                ),
                1,
            )
            self.assertEqual(
                db.scalar(
                    text("SELECT status FROM dispatch.loads WHERE id=:lid"), args
                ),
                "booked",
            )
            rows = db.execute(
                text("SELECT id,status FROM dispatch.offers WHERE load_id=:lid"), args
            ).all()
            self.assertEqual(sorted(r.status for r in rows), ["accepted", "declined"])
            self.assertEqual(
                str(next(r.id for r in rows if r.status == "accepted")),
                winner["offer_id"],
            )

    async def test_replay_and_hidden_history(self):
        key = uuid4()
        first, second = await asyncio.gather(
            self.accept(retry=key), self.accept(retry=key)
        )
        self.assertEqual(
            [first.status_code, second.status_code],
            [201, 201],
            [first.text, second.text],
        )
        self.assertEqual(first.json(), second.json())
        self.assertEqual(
            (await self.accept(retry=key, expected_price_pkr="1.50")).status_code, 409
        )
        self.assertEqual((await self.accept()).status_code, 409)
        path = "bookings/" + first.json()["id"]
        self.assertEqual(
            (await self.client.get(path, headers=self.headers)).status_code, 200
        )
        await self.call(self.user, "GET", path + "/events", 404)
        page = await self.call(
            self.customer, "GET", "bookings?status=confirmed&load_id=" + self.load, 200
        )
        self.assertEqual(len(page["items"]), 1)
        history = await self.call(self.customer, "GET", path + "/events", 200)
        self.assertEqual([r["event"] for r in history["items"]], ["confirmed"])
        with self.engine.connect() as db:
            for table, column in (
                ("audit_logs", "target_id"),
                ("outbox_events", "resource_id"),
            ):
                self.assertEqual(
                    db.scalar(
                        text(
                            f"SELECT count(*) FROM dispatch.{table} WHERE {column}=:id"
                        ),
                        {"id": first.json()["id"]},
                    ),
                    1,
                )
            with self.assertRaises(IntegrityError):
                db.execute(
                    text(
                        "UPDATE dispatch.booking_events SET summary='tamper' WHERE booking_id=:id"
                    ),
                    {"id": first.json()["id"]},
                )

    async def test_unauthorized_stale_and_unavailable(self):
        self.assertEqual((await self.accept(headers=self.headers)).status_code, 404)
        self.assertEqual((await self.accept(load_id=str(uuid4()))).status_code, 404)
        for change in ({"expected_revision": 2}, {"expected_price_pkr": "1.26"}):
            response = await self.accept(**change)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()["error"]["code"], "OFFER_STALE")
        self.assertEqual((await self.accept(payment_mode="card")).status_code, 422)
        await self.call(self.user, "PATCH", self.vehicle, 200, {"capacity_kg": "1.00"})
        path = await self.confirm()
        endpoint = path + "/personal-service"
        missing = {k: v for k, v in self.schedule.items() if k != "vehicle_id"}
        self.assertEqual((await self.post(endpoint, missing)).status_code, 422)
        self.assertEqual((await self.post(endpoint, self.schedule)).status_code, 409)
        booking = await self.call(self.customer, "GET", path, 200)
        self.assertEqual(booking["status"], "confirmed")

    async def test_arrangements_and_progress(self):
        path = await self.confirm()
        pay = path + "/arrangements"
        await self.call(self.customer, "POST", pay, 422, {"event": "paid"})
        await self.call(
            self.customer,
            "POST",
            pay,
            422,
            {"event": "proposed", "account": "forbidden"},
        )
        await self.call(
            self.customer,
            "POST",
            pay,
            201,
            {"event": "proposed", "summary": "Direct at delivery"},
        )
        await self.call(self.customer, "POST", pay, 403, {"event": "agreed"})
        self.assertEqual((await self.post(pay, {"event": "agreed"})).status_code, 201)
        service = path + "/personal-service"
        self.assertEqual(
            (
                await self.post(service, {**self.schedule, "vehicle_id": str(uuid4())})
            ).status_code,
            409,
        )
        scheduled = await self.post(service, self.schedule)
        self.assertEqual(scheduled.status_code, 200, scheduled.text)
        self.assertEqual(scheduled.json()["status"], "scheduled")
        progress = path + "/progress"
        self.assertEqual(
            (await self.post(progress, {"event": "delivered"})).status_code, 409
        )
        self.assertEqual(
            (await self.post(progress, {"event": "in_transit"})).status_code, 200
        )
        await self.call(
            self.customer,
            "POST",
            path + "/cancellation",
            409,
            {"event": "requested", "reason": "Too late"},
        )
        self.assertEqual(
            (await self.post(progress, {"event": "delayed"})).json()["status"],
            "in_transit",
        )
        result = await self.post(progress, {"event": "delivered"})
        self.assertEqual(result.json()["status"], "delivered")
        self.assertEqual(result.json()["arrangement"], "agreed")
        page = await self.call(self.customer, "GET", path + "/events?limit=2", 200)
        self.assertEqual([e["seq"] for e in page["items"]], [1, 2])
        more = await self.call(
            self.customer, "GET", path + "/events?cursor=" + page["next_cursor"], 200
        )
        self.assertEqual(more["items"][0]["seq"], 3)

    async def test_cancellation_releases_and_blocks_start(self):
        path = await self.confirm()
        await self.post(path + "/personal-service", self.schedule)
        route = path + "/cancellation"
        request = {"event": "requested", "reason": "Fictional change"}
        await self.call(self.customer, "POST", route, 200, request)
        self.assertEqual(
            (await self.post(path + "/progress", {"event": "in_transit"})).status_code,
            409,
        )
        approval = {"event": "approved", "reason": "Fictional mutual approval"}
        await self.call(self.customer, "POST", route, 403, approval)
        result = await self.post(route, {**approval, "event": "rejected"})
        self.assertEqual(result.json()["status"], "scheduled")
        self.assertEqual(result.json()["cancellation"], "none")
        await self.call(self.customer, "POST", route, 200, request)
        cancelled = await self.post(route, approval)
        self.assertEqual(cancelled.json()["status"], "cancelled")
        self.assertEqual(cancelled.json()["cancellation"], "approved")
        self.assertEqual((await self.accept()).status_code, 409)
        self.assertEqual(
            (await self.call(self.customer, "GET", "loads/" + self.load, 200))[
                "status"
            ],
            "cancelled",
        )
        with self.engine.connect() as db:
            self.assertEqual(
                db.scalar(
                    text(
                        "SELECT status FROM dispatch.personal_services WHERE booking_id=:id"
                    ),
                    {"id": cancelled.json()["id"]},
                ),
                "cancelled",
            )
        await self.call(
            self.user, "PATCH", self.vehicle, 200, {"status": "unavailable"}
        )
