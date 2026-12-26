"""Shared fictional dispatch setup."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from offer_case import OfferCase


class TripCase(OfferCase):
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
