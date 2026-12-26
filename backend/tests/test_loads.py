"""Fictional customer and transporter HTTP flows on disposable PostgreSQL."""

from datetime import datetime, timedelta, timezone
from io import BytesIO
from uuid import uuid4

from account_case import AccountCase
from PIL import Image, PngImagePlugin
from sqlalchemy import text

from scripts.seed_demo import demo_id


class LoadTests(AccountCase):
    async def asyncSetUp(self):
        _, self.customer = await self.account()
        self.start = datetime.now(timezone(timedelta(hours=5))) + timedelta(days=2)
        self.payload = {
            "pickup_id": str(demo_id("Lahore")),
            "pickup_address": "Private depot 42",
            "destination_id": str(demo_id("Faisalabad")),
            "destination_address": "Private gate 23",
            "pickup_start": self.start.isoformat(),
            "pickup_end": (self.start + timedelta(hours=2)).isoformat(),
            "goods_type": "Fictional cargo 03000000000",
            "goods_category": "textiles",
            "weight_kg": "2000.125",
            "category_id": str(demo_id("category")),
            "notes": "Private contact 03000000000",
            "dimensions_cm": {"length": 100, "width": 50, "height": 25},
        }

    async def draft(self, payload=None, retry=None):
        result = await self.call(
            self.customer,
            "POST",
            "loads",
            201,
            self.payload if payload is None else payload,
            retry,
        )
        return "loads/" + result["id"]

    async def test_validation_and_partial_drafts(self):
        for bad in (
            {"weight_kg": 0},
            {"weight_kg": -1},
            {"weight_kg": True},
            {"weight_kg": "0.0001"},
            {"goods_type": "  "},
            {"status": "open"},
            {"customer_id": str(uuid4())},
            {"dimensions_cm": {"width": -1, "length": 2, "height": 1}},
            {"pickup_coordinates": {"lat": 91, "lon": 3}},
            {"pickup_start": "2020-01-01T10:00:00+05:00"},
            {"pickup_start": "2030-10-12T10:00:00"},
            {"pickup_end": self.payload["pickup_start"]},
            {"category_id": str(uuid4())},
        ):
            await self.call(
                self.customer, "POST", "loads", 422, {**self.payload, **bad}
            )
        path = await self.draft({})
        await self.call(self.customer, "POST", path + "/publish", 422)
        await self.call(
            self.customer,
            "PATCH",
            path,
            200,
            {**self.payload, "destination_address": None},
        )
        await self.call(self.customer, "POST", path + "/publish", 422)
        await self.call(
            self.customer,
            "PATCH",
            path,
            200,
            {
                "destination_id": None,
                "destination_coordinates": {"lat": 31.412345, "lon": 73.123456},
            },
        )
        published = await self.call(self.customer, "POST", path + "/publish", 200)
        self.assertEqual(published["pickup_date"], self.start.date().isoformat())
        await self.call(self.customer, "PATCH", path, 422, {"weight_kg": None})
        await self.call(self.customer, "PATCH", path, 200, {"weight_kg": "10.500"})

    async def test_ownership_filters_and_retries(self):
        _, other = await self.account()
        key = uuid4()
        path = await self.draft(retry=key)
        self.assertEqual(path, await self.draft(retry=key))
        await self.call(self.customer, "POST", "loads", 409, {"weight_kg": 1}, key)
        for verb, tail, body in (
            ("GET", "", None),
            ("PATCH", "", {"notes": "X"}),
            ("POST", "/cancel", {"reason": "Denied"}),
            ("POST", "/publish", None),
        ):
            await self.call(other, verb, path + tail, 404, body)
        self.assertEqual(
            (await self.call(other, "GET", "users/me/loads", 200))["items"], []
        )
        await self.draft()
        url = (
            "users/me/loads?limit=1&status=draft&pickup_id=" + self.payload["pickup_id"]
        )
        first = await self.call(self.customer, "GET", url, 200)
        cursor = first["next_cursor"]
        second = await self.call(self.customer, "GET", url + "&cursor=" + cursor, 200)
        self.assertNotEqual(first["items"][0]["id"], second["items"][0]["id"])
        self.assertIsNone(second["next_cursor"])
        await self.call(other, "GET", url + "&cursor=" + cursor, 400)
        await self.call(self.customer, "GET", "users/me/loads?cursor=" + cursor, 400)
        await self.call(
            self.customer, "POST", path + "/cancel", 200, {"reason": "Fictional change"}
        )
        await self.call(self.customer, "PATCH", path, 409, {"notes": "Closed"})

    async def test_marketplace_minimization_and_expiry(self):
        _, user = await self.account()
        profile = await self.call(
            user, "POST", "users/me/roles", 200, {"role": "transporter"}
        )
        headers = {
            "Authorization": "Bearer " + user,
            "X-Carrier-Id": profile["personal_carrier_id"],
        }
        path = await self.draft(
            {
                **self.payload,
                "destination_id": None,
                "destination_address": None,
                "destination_coordinates": {"lat": 31.412345, "lon": 73.123456},
            }
        )
        await self.call(self.customer, "POST", path + "/publish", 200)
        detail = "marketplace/" + path
        self.assertEqual(
            (await self.client.get(detail, headers=headers)).status_code, 404
        )
        vehicle = await self.call(
            user,
            "POST",
            "users/me/vehicles",
            201,
            {
                "registration": "Fictional-51",
                "city_id": self.payload["pickup_id"],
                "category_id": self.payload["category_id"],
                "capacity_kg": "2000",
                "available_from": self.start.date().isoformat(),
                "available_until": (self.start.date() + timedelta(days=3)).isoformat(),
            },
        )
        self.assertEqual(
            (await self.client.get(detail, headers=headers)).status_code, 404
        )
        await self.call(
            user,
            "PATCH",
            "users/me/vehicles/" + vehicle["id"],
            200,
            {"capacity_kg": "2000.125"},
        )
        for url in (detail, "loads?pickup_date=" + self.start.date().isoformat()):
            response = await self.client.get(url, headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            for secret in (
                "customer_id",
                "phone",
                "address",
                "03000000000",
                "goods_type",
                "notes",
                "31.412345",
                "73.123456",
                "coordinates",
            ):
                self.assertNotIn(secret, response.text)
            self.assertIn(path.split("/")[1], response.text)
        await self.call(user, "GET", path, 404)
        await self.call(user, "GET", path + "/images", 404)
        fake = {**headers, "X-Carrier-Id": str(demo_id("carrier-b"))}
        self.assertEqual((await self.client.get(detail, headers=fake)).status_code, 403)
        with self.engine.begin() as db:
            db.execute(
                text("""UPDATE dispatch.loads SET pickup_date=(now() AT TIME ZONE 'Asia/Karachi' - interval '2 days')::date,
             pickup_start=now()-interval '2 days',pickup_end=now()-interval '1 day' WHERE id=:id"""),
                {"id": path.split("/")[1]},
            )
        self.assertEqual(
            (await self.client.get(detail, headers=headers)).status_code, 404
        )
        self.assertEqual(
            (await self.call(self.customer, "GET", path, 200))["status"], "expired"
        )

    async def test_photos_private_and_bounded(self):
        _, other = await self.account()
        path = await self.draft()
        photos = path + "/images"
        buf = BytesIO()
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("Private", "Private depot 42")
        Image.new("RGB", (8, 8)).save(buf, format="PNG", pnginfo=metadata)

        async def upload(raw, code, user=self.customer, mime="image/png"):
            r = await self.client.post(
                photos,
                headers={
                    "Authorization": "Bearer " + user,
                    "Idempotency-Key": str(uuid4()),
                },
                files={"file": ("../../x.png", raw, mime)},
            )
            self.assertEqual(r.status_code, code, r.text)
            self.assertNotIn("object_key", r.text)
            return r.json()

        await upload(b"invalid", 415)
        await upload(buf.getvalue(), 415, mime="image/jpeg")
        await upload(b"x" * 5000001, 413)
        await upload(buf.getvalue(), 404, user=other)
        for _ in range(5):
            doc = await upload(buf.getvalue(), 201)
        await upload(buf.getvalue(), 409)
        self.assertEqual(
            len((await self.call(self.customer, "GET", photos, 200))["items"]), 5
        )
        url = photos + "/" + doc["id"]
        await self.call(other, "GET", url, 404)
        r = await self.client.get(
            url, headers={"Authorization": "Bearer " + self.customer}
        )
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(b"Private depot", r.content)
        self.assertEqual(r.headers["cache-control"], "no-store")
        await self.call(self.customer, "DELETE", url, 204)
        await upload(buf.getvalue(), 201)
        await self.call(self.customer, "POST", path + "/publish", 200)
        await upload(buf.getvalue(), 409)

    async def test_offer_history_locks_edits_and_cancel_closes_bids(self):
        path = await self.draft()
        result = await self.call(self.customer, "POST", path + "/publish", 200)
        with self.engine.begin() as db:
            db.execute(
                text("""INSERT INTO dispatch.offers(load_id,carrier_id,submitted_by,revision,price_pkr,status)
                VALUES(:lid,:cid,:uid,1,1,'submitted')"""),
                {
                    "lid": result["id"],
                    "cid": demo_id("carrier-a"),
                    "uid": demo_id("owner-a"),
                },
            )
        await self.call(
            self.customer, "PATCH", path, 409, {"goods_type": "New description"}
        )
        self.assertEqual(
            (await self.call(self.customer, "GET", path, 200))["goods_type"],
            self.payload["goods_type"],
        )
        await self.call(
            self.customer,
            "POST",
            path + "/cancel",
            200,
            {"reason": "Fictional cancellation"},
        )
        with self.engine.connect() as db:
            self.assertEqual(
                db.scalar(
                    text("SELECT status FROM dispatch.offers WHERE load_id=:lid"),
                    {"lid": result["id"]},
                ),
                "cancelled",
            )

    async def test_company_visibility_requires_active_mandate(self):
        _, agent = await self.account()
        company = await self.call(
            agent, "POST", "companies", 201, {"name": "Fictional Carrier"}
        )
        vehicle = {
            "registration": "Fictional-12",
            "category_id": self.payload["category_id"],
            "city_id": self.payload["pickup_id"],
            "capacity_kg": "3000",
            "available_from": self.start.date().isoformat(),
            "available_until": (self.start.date() + timedelta(days=3)).isoformat(),
        }
        await self.call(
            agent, "POST", "companies/" + company["id"] + "/vehicles", 201, vehicle
        )
        path = await self.draft()
        await self.call(self.customer, "POST", path + "/publish", 200)
        headers = {
            "Authorization": "Bearer " + agent,
            "X-Carrier-Id": company["carrier_id"],
        }
        response = await self.client.get("marketplace/" + path, headers=headers)
        self.assertEqual(response.status_code, 403)
        await self.call(agent, "POST", "users/me/roles", 200, {"role": "transporter"})
        response = await self.client.get("marketplace/" + path, headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn("Private", response.text)
        with self.engine.begin() as db:
            db.execute(
                text(
                    "UPDATE dispatch.company_members SET can_bid=false WHERE company_id=:cid"
                ),
                {"cid": company["id"]},
            )
        response = await self.client.get("marketplace/" + path, headers=headers)
        self.assertEqual(response.status_code, 403)

    async def test_transporter_only_and_unauthenticated_cannot_post(self):
        self.assertEqual((await self.client.get("users/me/loads")).status_code, 401)
        user = await self.call(self.customer, "GET", "users/me", 200)
        await self.call(
            self.customer, "POST", "users/me/roles", 200, {"role": "transporter"}
        )
        with self.engine.begin() as db:
            db.execute(
                text(
                    "UPDATE dispatch.user_roles SET revoked_at=now() WHERE user_id=:uid AND role='customer'"
                ),
                {"uid": user["id"]},
            )
        await self.call(self.customer, "POST", "loads", 403, self.payload)
