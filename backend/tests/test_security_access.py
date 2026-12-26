"""Two fictional owners, distinct firms, real restricted PostgreSQL sessions."""

from io import BytesIO
from uuid import uuid4

from PIL import Image
from trip_case import TripCase


class CompanyBoundaryTests(TripCase):
    async def test_two_owners_cannot_share_private_records(self):
        other, _, vehicle_b = await self.transporter(company=True)
        root_b = vehicle_b.split("/vehicles/")[0]
        self.assertNotEqual(self.root, root_b)
        await self.call(other, "GET", vehicle_b, 200)
        vehicle = self.root + "/vehicles/" + self.pair["vehicle_id"]
        driver = self.root + "/drivers/" + self.did
        trip = await self.plan()
        await self.call(self.owner, "POST", trip + "/assignments", 201, self.pair)
        cost = {
            "kind": "fuel",
            "amount_pkr": "1.25",
            "incurred_on": "2025-01-02",
            "notes": "Fictional expense",
        }
        expense = await self.call(self.owner, "POST", trip + "/expenses", 201, cost)
        paths = [
            vehicle,
            driver,
            trip,
            self.root + "/expenses/" + expense["id"],
            trip + "/profit",
        ]
        image = BytesIO()
        Image.new("RGB", (8, 8)).save(image, format="PNG")
        for parent in (vehicle, driver):
            docs = parent + "/documents"
            headers = {
                "Authorization": "Bearer " + self.owner,
                "Idempotency-Key": str(uuid4()),
            }
            upload = await self.client.post(
                docs,
                headers=headers,
                files={"file": ("demo.png", image.getvalue(), "image/png")},
            )
            self.assertEqual(upload.status_code, 201, upload.text)
            paths.extend([docs, docs + "/" + upload.json()["id"]])

        for path in paths:
            with self.subTest(path=path):
                valid = await self.client.get(
                    path, headers={"Authorization": "Bearer " + self.owner}
                )
                self.assertEqual(valid.status_code, 200)
                for scope in (self.root, root_b):
                    foreign = scope + path.removeprefix(self.root)
                    result = await self.call(other, "GET", foreign, 404)
                    self.assertEqual(result["error"]["code"], "NOT_FOUND")
        for scope in (self.root, root_b):
            await self.call(
                other,
                "POST",
                scope + trip.removeprefix(self.root) + "/expenses",
                404,
                cost,
            )
