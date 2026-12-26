"""Explicitly opt in via scripts.test_auth --live-routes. Requires Vite on 5173."""

import asyncio
import json
import socket
from pathlib import Path

import uvicorn
from trip_case import TripCase


class LiveRoutes(TripCase):
    async def test_web_previews(self):
        offer = (await self.post(headers=self.firm)).json()
        booking = await self.call(
            self.customer,
            "POST",
            "offers/" + offer["id"] + "/accept",
            201,
            {
                "load_id": self.load,
                "expected_revision": offer["revision"],
                "expected_price_pkr": offer["price_pkr"],
            },
        )
        open_load = await self.publish()
        trip = await self.plan()
        company = self.root.split("/")[-1]
        customer = "/dashboard/customer/personal"
        carrier = "/dashboard/transporter/" + company
        checks = [
            ("shipment", self.customer, customer + "/loads/" + open_load),
            ("booking", self.customer, customer + "/bookings/" + booking["id"]),
            (
                "progress",
                self.customer,
                customer + "/bookings/" + booking["id"] + "/status",
            ),
            ("marketplace", self.owner, carrier + "/loads/" + open_load),
            (
                "carrier progress",
                self.owner,
                carrier + "/bookings/" + booking["id"] + "/status",
            ),
            (
                "fleet trip",
                self.owner,
                "/dashboard/owner/" + company + "/trips/" + trip.split("/")[-1],
            ),
        ]
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            server = uvicorn.Server(
                uvicorn.Config(
                    self.client._transport.app, log_level="warning", access_log=False
                )
            )
            task = asyncio.create_task(server.serve(sockets=[sock]))
            try:
                for _ in range(100):
                    if server.started or task.done():
                        break
                    await asyncio.sleep(0.1)
                self.assertTrue(server.started)
                proc = await asyncio.create_subprocess_exec(
                    "node",
                    "live-routes.mjs",
                    cwd=Path(__file__).resolve().parents[2] / "frontend-web",
                    stdin=asyncio.subprocess.PIPE,
                )
                await proc.communicate(
                    json.dumps({"port": port, "checks": checks}).encode()
                )
                self.assertEqual(proc.returncode, 0)
            finally:
                server.should_exit = True
                await task
