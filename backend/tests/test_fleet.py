"""Fictional HTTP and constraint tests on disposable PostgreSQL only."""

from io import BytesIO
from uuid import uuid4

from account_case import AccountCase
from PIL import Image, PngImagePlugin
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from scripts.seed_demo import demo_id

DATA = {
    "registration": "demo-123",
    "category_id": str(demo_id("category")),
    "capacity_kg": "2000.000",
    "city_id": str(demo_id("Lahore")),
    "available_from": "2032-03-10",
    "available_until": "2032-03-20",
}


class FleetTests(AccountCase):
    async def asyncSetUp(self):
        _, self.owner = await self.account()
        self.root = await self.company(self.owner)
        self.vehicles = self.root + "/vehicles"
        self.drivers = self.root + "/drivers"

    async def company(self, token):
        company = await self.call(
            token, "POST", "companies", 201, {"name": "Fictional Fleet"}
        )
        return "companies/" + company["id"]

    async def staff(self, dispatcher=False):
        email, user = await self.account()
        invitation = await self.call(
            self.owner,
            "POST",
            self.root + "/members",
            201,
            {"email": email, "is_dispatcher": dispatcher, "is_driver": not dispatcher},
        )
        await self.call(
            user, "POST", self.root + "/members/" + invitation["id"] + "/accept", 200
        )
        return user, invitation["user_id"]

    async def test_truck_specs(self):
        for invalid in (
            {"body_type": "   "},
            {"body_type": "x" * 61},
            {"cargo_length_ft": True},
            {"cargo_length_ft": "-1"},
            {"cargo_length_ft": "0"},
            {"cargo_length_ft": "1.001"},
        ):
            await self.call(self.owner, "POST", self.vehicles, 422, {**DATA, **invalid})
        truck = await self.call(
            self.owner,
            "POST",
            self.vehicles,
            201,
            {**DATA, "body_type": " Box truck ", "cargo_length_ft": "40"},
        )
        path = self.vehicles + "/" + truck["id"]
        self.assertEqual(truck["body_type"], "Box truck")
        self.assertEqual(truck["cargo_length_ft"], "40.00")
        await self.call(self.owner, "PATCH", path, 200, {"cargo_length_ft": "39.25"})
        saved = await self.call(self.owner, "GET", path, 200)
        self.assertEqual(saved["cargo_length_ft"], "39.25")
        self.assertEqual(saved["capacity_kg"], DATA["capacity_kg"])

    async def test_capacity_and_crud(self):
        for bad in (0, -1, True, "0.0001", "NaN", "Infinity", 1000000000):
            await self.call(
                self.owner, "POST", self.vehicles, 422, {**DATA, "capacity_kg": bad}
            )
        for bad in (
            {"available_until": DATA["available_from"]},
            {"verification_status": "verified"},
            {"city_id": str(uuid4())},
        ):
            await self.call(self.owner, "POST", self.vehicles, 422, {**DATA, **bad})
        key = uuid4()
        vehicle = await self.call(self.owner, "POST", self.vehicles, 201, DATA, key)
        self.assertEqual(
            vehicle, await self.call(self.owner, "POST", self.vehicles, 201, DATA, key)
        )
        path = self.vehicles + "/" + vehicle["id"]
        self.assertEqual(vehicle["verification_status"], "pending")
        self.assertEqual(
            (await self.call(self.owner, "GET", path, 200))["registration"], "DEMO-123"
        )
        await self.call(
            self.owner, "POST", path + "/capacity-check", 200, {"weight_kg": 2000}
        )
        await self.call(
            self.owner, "POST", path + "/capacity-check", 422, {"weight_kg": "2000.001"}
        )
        await self.call(self.owner, "PATCH", path, 422, {"capacity_kg": 0})
        updated = await self.call(
            self.owner,
            "PATCH",
            path,
            200,
            {"capacity_kg": "3000", "status": "maintenance"},
        )
        self.assertEqual(updated["capacity_kg"], "3000.000")
        self.assertEqual(
            len(
                (
                    await self.call(
                        self.owner, "GET", self.vehicles + "?min_capacity_kg=3000", 200
                    )
                )["items"]
            ),
            1,
        )
        await self.call(self.owner, "DELETE", path, 204)
        await self.call(self.owner, "GET", path, 404)
        await self.call(self.owner, "POST", self.vehicles, 201, DATA)

    async def test_duplicates_and_isolation(self):
        vehicle = await self.call(self.owner, "POST", self.vehicles, 201, DATA)
        await self.call(
            self.owner,
            "POST",
            self.vehicles,
            409,
            {**DATA, "registration": " Demo 123 "},
        )
        _, other = await self.account()
        elsewhere = await self.company(other) + "/vehicles"
        await self.call(other, "POST", elsewhere, 201, DATA)
        await self.call(other, "GET", self.vehicles, 404)
        foreign = elsewhere + "/" + vehicle["id"]
        await self.call(other, "GET", foreign, 404)
        await self.call(other, "PATCH", foreign, 404, {"capacity_kg": 1})
        await self.call(other, "DELETE", foreign, 404)
        dispatcher, _ = await self.staff(True)
        await self.call(dispatcher, "GET", self.vehicles, 200)
        await self.call(dispatcher, "POST", self.vehicles, 403, DATA)

    async def test_independent(self):
        path = "users/me/vehicles"
        await self.call(self.owner, "GET", path, 403)
        await self.call(
            self.owner, "POST", "users/me/roles", 200, {"role": "transporter"}
        )
        item = await self.call(self.owner, "POST", path, 201, DATA)
        await self.call(self.owner, "POST", path, 409, DATA)
        await self.call(self.owner, "POST", self.vehicles, 201, DATA)
        _, other = await self.account()
        await self.call(other, "POST", "users/me/roles", 200, {"role": "transporter"})
        await self.call(other, "GET", path + "/" + item["id"], 404)
        await self.call(
            self.owner, "PATCH", path + "/" + item["id"], 200, {"status": "unavailable"}
        )
        await self.call(self.owner, "DELETE", path + "/" + item["id"], 204)

    async def test_driver_privacy_and_permissions(self):
        driver, uid = await self.staff()
        dispatcher, did = await self.staff(True)
        body = {"user_id": uid, "license_number": "Fictional-LIC"}
        await self.call(self.owner, "POST", self.drivers, 422, {**body, "user_id": did})
        result = await self.call(self.owner, "POST", self.drivers, 201, body)
        self.assertNotIn("license_number", result)
        self.assertIn("email", result)
        self.assertEqual(result["display_name"], "Fictional User")
        await self.call(self.owner, "POST", self.drivers, 409, body)
        path = self.drivers + "/" + result["id"]
        await self.call(driver, "GET", path, 403)
        view = await self.call(dispatcher, "GET", path, 200)
        for field in ("email", "phone", "document_ids", "license_number"):
            self.assertNotIn(field, view)
        await self.call(dispatcher, "GET", path + "/documents", 403)
        await self.call(self.owner, "PATCH", path, 200, {"status": "off_duty"})
        await self.call(self.owner, "PATCH", path, 422, {"license_status": "verified"})
        await self.call(self.owner, "DELETE", path, 204)
        await self.call(self.owner, "GET", path, 404)
        await self.call(driver, "GET", self.root, 404)

    async def test_private_upload(self):
        v = await self.call(self.owner, "POST", self.vehicles, 201, DATA)
        path = self.vehicles + "/" + v["id"] + "/documents"
        buf = BytesIO()
        info = PngImagePlugin.PngInfo()
        info.add_text("private", "fictional-secret")
        Image.new("RGB", (8, 8)).save(buf, format="PNG", pnginfo=info)
        headers = {"Authorization": "Bearer " + self.owner}

        async def upload(data, status):
            r = await self.client.post(
                path,
                headers={**headers, "Idempotency-Key": str(uuid4())},
                files={"file": ("../../fake.png", data, "image/png")},
            )
            self.assertEqual(r.status_code, status, r.text)
            return r.json()

        await upload(b"invalid", 415)
        await upload(b"x" * 5000001, 413)
        doc = await upload(buf.getvalue(), 201)
        self.assertNotIn("object_key", doc)
        self.assertNotIn("fake.png", str(doc))
        view = await self.call(self.owner, "GET", path, 200)
        self.assertEqual(view["items"][0]["id"], doc["id"])
        url = path + "/" + doc["id"]
        r = await self.client.get(url, headers=headers)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(b"fictional-secret", r.content)
        self.assertEqual(r.headers["content-type"], "image/png")
        _, other = await self.account()
        await self.call(other, "GET", url, 404)
        await self.call(self.owner, "DELETE", url, 204)
        await self.call(self.owner, "GET", url, 404)

    async def test_driver_and_personal_files(self):
        _, uid = await self.staff()
        driver = await self.call(
            self.owner,
            "POST",
            self.drivers,
            201,
            {"user_id": uid, "license_number": "Demo-99"},
        )
        await self.call(
            self.owner, "POST", "users/me/roles", 200, {"role": "transporter"}
        )
        vehicle = await self.call(self.owner, "POST", "users/me/vehicles", 201, DATA)
        image = BytesIO()
        Image.new("RGB", (3, 3)).save(image, format="JPEG")
        for parent in (
            self.drivers + "/" + driver["id"],
            "users/me/vehicles/" + vehicle["id"],
        ):
            path = parent + "/documents"
            headers = {
                "Authorization": "Bearer " + self.owner,
                "Idempotency-Key": str(uuid4()),
            }
            files = {"file": ("fictional.jpg", image.getvalue(), "image/jpeg")}
            doc = await self.client.post(path, headers=headers, files=files)
            self.assertEqual(doc.status_code, 201, doc.text)
            replay = await self.client.post(path, headers=headers, files=files)
            self.assertEqual(replay.json(), doc.json())
            record = await self.call(self.owner, "GET", parent, 200)
            self.assertEqual(record["document_ids"], [doc.json()["id"]])
            await self.call(self.owner, "DELETE", parent, 204)
            await self.call(self.owner, "GET", path + "/" + doc.json()["id"], 404)

    async def test_membership_revocation_updates_driver_filter(self):
        _, uid = await self.staff()
        await self.call(
            self.owner,
            "POST",
            self.drivers,
            201,
            {"user_id": uid, "license_number": "Demo-88"},
        )
        members = await self.call(
            self.owner, "GET", self.root + "/members?role=driver", 200
        )
        await self.call(
            self.owner,
            "DELETE",
            self.root + "/members/" + members["items"][0]["id"],
            204,
        )
        for state, total in (("available", 0), ("suspended", 1)):
            page = await self.call(
                self.owner, "GET", self.drivers + "?status=" + state, 200
            )
            self.assertEqual(len(page["items"]), total)

    def test_assignment_rejects_overweight(self):
        with self.engine.connect() as db:
            db.execute(
                text("UPDATE dispatch.vehicles SET capacity_kg=999 WHERE id=:id"),
                {"id": demo_id("vehicle-b-0")},
            )
            with self.assertRaises(IntegrityError) as failure:
                db.execute(
                    text("""INSERT INTO dispatch.assignments(company_id,trip_id,vehicle_id,driver_id,assigned_by,window_,status)
                SELECT company_id,id,:vehicle,:driver,:actor,window_,'reserved' FROM dispatch.trips WHERE id=:trip"""),
                    {
                        "vehicle": demo_id("vehicle-b-0"),
                        "driver": demo_id("driver-row-b-0"),
                        "actor": demo_id("owner-b"),
                        "trip": demo_id("trip-b"),
                    },
                )
            self.assertEqual(failure.exception.orig.sqlstate, "23514")
