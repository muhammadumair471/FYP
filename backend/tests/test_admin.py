"""Synthetic data. Only the scratch database owner grants test roles."""

from io import BytesIO
from uuid import uuid4

from offer_case import OfferCase
from PIL import Image
from sqlalchemy import text


class AdminTests(OfferCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        _, self.admin = await self.account()
        self.actor = await self.grant(self.admin)
        self.decision = {"decision": "approved", "reason": "Synthetic review complete"}

    async def grant(self, token):
        uid = (await self.call(token, "GET", "users/me", 200))["id"]
        with self.engine.begin() as db:
            db.execute(
                text(
                    "INSERT INTO dispatch.user_roles(user_id,role) VALUES (:uid,'admin')"
                ),
                {"uid": uid},
            )
        return uid

    async def test_deny_all_admin_paths(self):
        for kind in ["verifications", "documents", "reports", "loads", "audit-logs"]:
            prefix = "admin/" + kind
            await self.call(self.customer, "GET", prefix, 403)
            self.assertEqual((await self.client.get(prefix)).status_code, 401)
            if kind == "audit-logs":
                continue
            detail = prefix + "/" + str(uuid4())
            if kind == "loads":
                await self.call(
                    self.user,
                    "POST",
                    detail + "/moderation",
                    403,
                    {"reason": "Synthetic"},
                )
            else:
                await self.call(self.user, "GET", detail, 403)
                await self.call(
                    self.user, "POST", detail + "/decision", 403, self.decision
                )
        with self.engine.begin() as db:
            db.execute(
                text(
                    "UPDATE dispatch.user_roles SET revoked_at=now() WHERE user_id=:id AND role='admin'"
                ),
                {"id": self.actor},
            )
        await self.call(self.admin, "GET", "admin/audit-logs", 403)

    async def test_verification_and_audit(self):
        body = {
            "subject_type": "transporter",
            "statement": "Synthetic profile statement",
        }
        case = await self.call(self.user, "POST", "verifications", 201, body)
        await self.call(self.user, "POST", "verifications", 409, body)
        await self.grant(self.user)
        path = "admin/verifications/" + case["id"] + "/decision"
        await self.call(self.user, "POST", path, 403, self.decision)
        await self.call(self.admin, "POST", path, 422, {**self.decision, "reason": " "})
        retry = uuid4()
        for _ in range(2):
            result = await self.call(
                self.admin, "POST", path, 200, self.decision, retry
            )
            self.assertEqual(result["status"], "approved")
        await self.call(self.admin, "POST", path, 409, self.decision)
        audit = await self.call(
            self.admin, "GET", "admin/audit-logs?target_id=" + case["id"], 200
        )
        (row,) = audit["items"]
        self.assertEqual(row["actor_id"], self.actor)
        self.assertEqual(row["reason"], self.decision["reason"])
        self.assertTrue(row["created_at"])
        self.assertEqual(
            (await self.call(self.customer, "GET", "verifications", 200))["items"], []
        )
        owner, _, vehicle = await self.transporter(company=True)
        cid = vehicle.split("/")[1]
        data = {**body, "subject_type": "company", "company_id": cid}
        await self.call(self.user, "POST", "verifications", 404, data)
        company = await self.call(owner, "POST", "verifications", 201, data)
        await self.call(
            self.admin,
            "POST",
            "admin/verifications/" + company["id"] + "/decision",
            200,
            self.decision,
        )
        self.assertEqual(
            (await self.call(owner, "GET", "companies/" + cid, 200))[
                "verification_status"
            ],
            "verified",
        )
        page = await self.call(
            self.admin, "GET", "admin/verifications?limit=1&status=approved", 200
        )
        self.assertTrue(page["next_cursor"])
        await self.call(
            self.admin,
            "GET",
            "admin/verifications?status=rejected&cursor=" + page["next_cursor"],
            400,
        )

    async def test_booking_cannot_be_removed(self):
        quote = (await self.post()).json()
        await self.call(
            self.customer,
            "POST",
            "offers/" + quote["id"] + "/accept",
            201,
            {
                "load_id": self.load,
                "expected_price_pkr": quote["price_pkr"],
                "expected_revision": quote["revision"],
            },
        )
        await self.call(
            self.admin,
            "POST",
            "admin/loads/" + self.load + "/moderation",
            409,
            {"reason": "Synthetic challenge"},
        )
        history = await self.call(
            self.admin, "GET", "admin/audit-logs?target_id=" + self.load, 200
        )
        self.assertFalse(history["items"])

    async def test_reporting_moderation(self):
        await self.post()
        report = await self.call(
            self.user,
            "POST",
            "reports",
            201,
            {"load_id": self.load, "statement": "Fictional report"},
        )
        await self.call(
            self.admin,
            "POST",
            "admin/reports/" + report["id"] + "/decision",
            200,
            self.decision,
        )
        path = "admin/loads?id=" + self.load
        listings = await self.call(self.admin, "GET", path, 200)
        self.assertEqual(len(listings["items"]), 1)
        self.assertNotIn("address", str(listings))
        command = "admin/loads/" + self.load + "/moderation"
        await self.call(
            self.admin, "POST", command, 200, {"reason": "Synthetic removal"}
        )
        self.assertFalse((await self.call(self.admin, "GET", path, 200))["items"])
        await self.call(
            self.admin, "POST", command, 409, {"reason": "Synthetic removal"}
        )
        with self.engine.connect() as db:
            self.assertEqual(
                db.scalar(
                    text("SELECT status FROM dispatch.offers WHERE load_id=:id"),
                    {"id": self.load},
                ),
                "cancelled",
            )

    async def test_document_metadata_only(self):
        buf = BytesIO()
        Image.new("RGB", (8, 8)).save(buf, format="PNG")
        result = await self.client.post(
            self.vehicle + "/documents",
            headers={
                "Authorization": "Bearer " + self.user,
                "Idempotency-Key": str(uuid4()),
            },
            files={"file": ("private.png", buf.getvalue(), "image/png")},
        )
        self.assertEqual(result.status_code, 201, result.text)
        path = "admin/documents/" + result.json()["id"]
        doc = await self.call(self.admin, "GET", path, 200)
        self.assertEqual(doc["status"], "pending")
        for value in [
            "private.png",
            "user_id",
            "object_key",
            "content",
            "license_number",
            "email",
            "phone",
        ]:
            self.assertNotIn(value, str(doc))
        decided = await self.call(
            self.admin,
            "POST",
            path + "/decision",
            200,
            {**self.decision, "decision": "rejected"},
        )
        self.assertEqual(decided["status"], "rejected")
