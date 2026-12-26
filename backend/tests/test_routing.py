"""Synthetic coordinates and OSRM fixtures. Never contact a routing host."""

import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from account_case import AccountCase
from sqlalchemy import insert

from app.core.config import Settings
from app.loads.schemas import Coordinates
from app.models import Location
from app.routing.service import OSRM, RouteService

A = Coordinates(lat=10, lon=20)
B = Coordinates(lat=11, lon=21)
LINE = {"type": "LineString", "coordinates": [[20, 10], [21, 11]]}
OK = {"code": "Ok", "routes": [{"distance": 1250, "duration": 121, "geometry": LINE}]}


def service(handler, interval=0, clock=lambda: 0):
    cfg = Settings(
        _env_file=None,
        osrm_base_url="https://router.invalid",
        osrm_min_interval_seconds=interval,
        osrm_cache_seconds=90,
        osrm_cache_entries=2,
    )
    return RouteService(cfg, OSRM(cfg, httpx.MockTransport(handler)), clock)


def estimate(s):
    return s.estimate(A, B, scope="a")


class RoutingTests(unittest.TestCase):
    def test_geojson_and_order(self):
        def respond(req):
            self.assertEqual(req.url.path, "/route/v1/driving/20.0,10.0;21.0,11.0")
            self.assertEqual(req.url.params["overview"], "simplified")
            self.assertEqual(req.url.params["geometries"], "geojson")
            self.assertNotIn("authorization", req.headers)
            return httpx.Response(200, json=OK)

        r = service(respond).estimate(A, B, scope="a", geometry=True)
        self.assertEqual(
            (r.status, r.distance_m, r.duration_s, r.provider),
            ("available", 1250, 121, "osrm"),
        )
        self.assertEqual(r.geometry.model_dump(mode="json"), LINE)
        self.assertIsNotNone(r.timestamp.tzinfo)

    def test_failures(self):
        def timeout(req):
            raise httpx.ReadTimeout("synthetic")

        for handler, reason in [
            (timeout, "timeout"),
            (lambda r: httpx.Response(503), "provider_error"),
            (lambda r: httpx.Response(400, json={"code": "NoSegment"}), "no_route"),
            (lambda r: httpx.Response(200, json={"code": "NoRoute"}), "no_route"),
            (lambda r: httpx.Response(200, text="broken"), "invalid_response"),
            (
                lambda r: httpx.Response(
                    200,
                    json={"code": "Ok", "routes": [{"distance": -1, "duration": 1}]},
                ),
                "invalid_response",
            ),
        ]:
            s = service(handler)
            r = estimate(s)
            self.assertEqual(
                (r.status, r.reason, r.distance_m, r.duration_s),
                ("unavailable", reason, None, None),
            )
            self.assertEqual(estimate(s).cached, reason == "no_route")
        disabled = RouteService(Settings(_env_file=None, osrm_base_url=None))
        self.assertEqual(estimate(disabled).reason, "provider_not_configured")

    def test_public_host_blocks_non_catalog_and_enforces_pacing(self):
        cfg = Settings(
            _env_file=None,
            osrm_base_url="https://routing.openstreetmap.de/routed-car",
            osrm_min_interval_seconds=0,
        )
        calls = []

        def respond(req):
            calls.append(req)
            return httpx.Response(200, json=OK)

        provider = OSRM(cfg, httpx.MockTransport(respond))
        self.assertEqual(provider.fetch(A, B, True).reason, "public_city_only")
        self.assertEqual(calls, [])
        routing = RouteService(cfg, provider, clock=lambda: 0)
        start = Coordinates(lat=31.558, lon=74.351)
        end = Coordinates(lat=31.416, lon=73.090)
        self.assertEqual(routing.estimate(start, end, scope="one").status, "available")
        self.assertEqual(
            routing.estimate(end, start, scope="two").reason, "rate_limited"
        )
        self.assertEqual(len(calls), 1)
        self.assertIn("DispatchAI", calls[0].headers["user-agent"])

    def test_cache(self):
        now = 0
        s = service(lambda r: httpx.Response(200, json=OK), clock=lambda: now)
        first = estimate(s)
        self.assertIsNone(first.geometry)
        self.assertEqual(estimate(s).timestamp, first.timestamp)
        self.assertTrue(estimate(s).cached)
        now = 91
        self.assertFalse(estimate(s).cached)
        self.assertFalse(s.estimate(B, A, scope="a").cached)
        self.assertFalse(s.estimate(A, B, scope="b").cached)
        self.assertFalse(estimate(s).cached)
        self.assertFalse(s.estimate(A, B, scope="a", geometry=True).cached)

    def test_pacing(self):
        now = 0
        s = service(
            lambda r: httpx.Response(429, headers={"Retry-After": "15"}), 1, lambda: now
        )
        self.assertEqual(estimate(s).retry_after_seconds, 15)
        now = 5
        self.assertEqual(s.estimate(B, A, scope="b").retry_after_seconds, 10)
        now = 15
        self.assertEqual(estimate(s).retry_after_seconds, 15)
        s = service(lambda r: httpx.Response(200, json=OK), 2)
        estimate(s)
        self.assertTrue(estimate(s).cached)
        self.assertEqual(s.estimate(B, A, scope="a").retry_after_seconds, 2)


class RouteAPI(AccountCase):
    def setUp(self):
        with patch(
            "app.main.RouteService",
            return_value=service(lambda r: httpx.Response(200, json=OK)),
        ):
            super().setUp()

    async def test_city_setup_and_public_privacy(self):
        from sqlalchemy import select

        from scripts.routing_cities import populate

        with self.engine.begin() as db:
            populate(db)
            populate(db)
            cities = dict(db.execute(select(Location.city, Location.id)).all())
        _, token = await self.account()
        service = self.client._transport.app.state.routing
        service.config.osrm_base_url = Settings(
            _env_file=None, osrm_base_url="https://routing.openstreetmap.de/routed-car"
        ).osrm_base_url
        body = {
            "origin": {"location_id": str(cities["Lahore"])},
            "destination": {"location_id": str(cities["Faisalabad"])},
            "geometry": True,
        }
        r = await self.call(token, "POST", "routes/estimate", 200, body)
        self.assertTrue(r["city_level"])
        self.assertEqual(r["status"], "available")
        body["origin"] = A.model_dump()
        r = await self.call(token, "POST", "routes/estimate", 200, body)
        self.assertEqual(r["reason"], "public_city_only")

    async def test_protected_catalog(self):
        path = "routes/estimate"
        body = {"origin": A.model_dump(), "destination": B.model_dump()}
        self.assertEqual((await self.client.post(path, json=body)).status_code, 401)
        _, token = await self.account()
        for invalid in [
            {"lat": 91, "lon": 0},
            {"lat": 0, "lon": -181},
            {"lat": True, "lon": 1},
            {"address": "unknown"},
        ]:
            await self.call(token, "POST", path, 422, {**body, "origin": invalid})
        r = await self.call(token, "POST", path, 200, body)
        self.assertFalse(r["city_level"])
        with self.engine.begin() as db:
            for status, lat, lon in [
                ("active", 10, 20),
                ("active", None, None),
                ("retired", 10, 20),
            ]:
                db.execute(
                    insert(Location).values(
                        id=(uid := uuid4()),
                        city=str(uid),
                        province="Synthetic",
                        status=status,
                        latitude=lat,
                        longitude=lon,
                    )
                )
                if status == "retired":
                    retired = uid
                elif lat is None:
                    missing = uid
                else:
                    active = uid
        for uid in [active, missing, retired]:
            body["origin"] = {"location_id": str(uid)}
            r = await self.call(
                token, "POST", path, 404 if uid == retired else 200, body
            )
            if uid == active:
                self.assertTrue(r["city_level"])
                self.assertEqual(r["duration_s"], 121)
            if uid == missing:
                self.assertEqual(r["reason"], "missing_coordinates")
