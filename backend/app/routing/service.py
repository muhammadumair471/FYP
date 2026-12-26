import json
from collections import OrderedDict
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from math import ceil
from threading import Lock
from time import monotonic
from typing import Annotated, Literal, Protocol

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.config import Settings
from app.loads.schemas import Coordinates
from app.routing.pakistan import PUBLIC_POINTS

Longitude = Annotated[float, Field(strict=True, ge=-180, le=180, allow_inf_nan=False)]
Latitude = Annotated[float, Field(strict=True, ge=-90, le=90, allow_inf_nan=False)]
Metric = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class Line(BaseModel):
    type: Literal["LineString"]
    coordinates: list[tuple[Longitude, Latitude]] = Field(
        min_length=2, max_length=10000
    )


class Road(BaseModel):
    distance: Metric
    duration: Metric
    geometry: Line | None = None


class Estimate(BaseModel):
    status: Literal["available", "unavailable"]
    provider: str = "osrm"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    distance_m: Metric | None = None
    duration_s: Metric | None = None
    geometry: Line | None = None
    reason: str | None = None
    retry_after_seconds: int | None = None
    cached: bool = False
    city_level: bool = False


def unavailable(reason: str, retry: int | None = None) -> Estimate:
    return Estimate(status="unavailable", reason=reason, retry_after_seconds=retry)


class RouteProvider(Protocol):
    def fetch(
        self, start: Coordinates, end: Coordinates, geometry: bool
    ) -> Estimate: ...


def retry_delay(value: str) -> int:
    try:
        if value.isdecimal() and len(value) <= 10:
            return max(1, int(value))
        return max(
            1, ceil((parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds())
        )
    except (ValueError, TypeError, OverflowError):
        return 60


class OSRM:
    def __init__(self, config: Settings, transport: httpx.BaseTransport | None = None):
        self.config = config
        self.transport = transport

    def fetch(self, start: Coordinates, end: Coordinates, geometry: bool) -> Estimate:
        cfg = self.config
        if not cfg.osrm_base_url:
            return unavailable("provider_not_configured")
        if cfg.public_osrm and any(
            (p.lat, p.lon) not in PUBLIC_POINTS for p in (start, end)
        ):
            return unavailable("public_city_only")
        base = str(cfg.osrm_base_url).rstrip("/")
        points = f"{start.lon},{start.lat};{end.lon},{end.lat}"
        url = f"{base}/route/v1/{cfg.osrm_profile}/{points}"
        params = {
            "overview": "simplified" if geometry else "false",
            "geometries": "geojson",
            "steps": "false",
            "alternatives": "false",
        }
        try:
            with (
                httpx.Client(
                    timeout=cfg.osrm_timeout_seconds,
                    transport=self.transport,
                    headers={
                        "User-Agent": "DispatchAI-FYP/1.0 (+https://github.com/muhammadumair471/FYP)"
                    },
                    trust_env=False,
                    follow_redirects=False,
                ) as client,
                client.stream("GET", url, params=params) as response,
            ):
                status = response.status_code
                if status == 429 or (
                    status == 503 and "Retry-After" in response.headers
                ):
                    return unavailable(
                        "rate_limited",
                        retry_delay(response.headers.get("Retry-After", "")),
                    )
                if status not in (200, 400):
                    return unavailable("provider_error")
                raw = bytearray()
                for chunk in response.iter_bytes():
                    if len(raw) + len(chunk) > 1_000_000:
                        return unavailable("invalid_response")
                    raw.extend(chunk)
            data = json.loads(raw)
            if not isinstance(data, dict):
                return unavailable("invalid_response")
            if data.get("code") in ("NoRoute", "NoSegment"):
                return unavailable("no_route")
            if (
                status != 200
                or data.get("code") != "Ok"
                or not isinstance(data.get("routes"), list)
            ):
                return unavailable("invalid_response")
            road = Road.model_validate(data["routes"][0])
            return Estimate(
                status="available",
                distance_m=road.distance,
                duration_s=road.duration,
                geometry=road.geometry if geometry else None,
            )
        except httpx.TimeoutException:
            return unavailable("timeout")
        except httpx.HTTPError:
            return unavailable("provider_error")
        except (ValidationError, ValueError, IndexError, RecursionError, OverflowError):
            return unavailable("invalid_response")


class RouteService:
    """Per-application bounded LRU, process-local request pacing and backoff."""

    def __init__(
        self, config: Settings, provider: RouteProvider | None = None, clock=monotonic
    ):
        self.config = config
        self.provider = provider or OSRM(config)
        self.clock = clock
        self.cache = OrderedDict()
        self.lock = Lock()
        self.next_call = 0.0

    def estimate(
        self,
        start: Coordinates,
        end: Coordinates,
        *,
        scope: str,
        geometry: bool = False,
    ) -> Estimate:
        if isinstance(self.provider, OSRM) and not self.config.osrm_base_url:
            return unavailable("provider_not_configured")
        key = (scope, start.lat, start.lon, end.lat, end.lon, geometry)
        with self.lock:
            now = self.clock()
            cached = self.cache.pop(key, None)
            if cached and cached[0] > now:
                self.cache[key] = cached
                return cached[1].model_copy(update={"cached": True})
            if now < self.next_call:
                return unavailable("rate_limited", ceil(self.next_call - now))
            interval = self.config.osrm_min_interval_seconds
            self.next_call = now + (
                max(1.1, interval) if self.config.public_osrm else interval
            )
        result = self.provider.fetch(start, end, geometry)
        with self.lock:
            now = self.clock()
            if result.retry_after_seconds:
                self.next_call = max(self.next_call, now + result.retry_after_seconds)
            ttl = self.config.osrm_cache_seconds
            if result.reason == "no_route":
                ttl = min(60, ttl)
            elif result.status != "available":
                ttl = 0
            if ttl:
                self.cache[key] = (now + ttl, result)
                while len(self.cache) > self.config.osrm_cache_entries:
                    self.cache.popitem(last=False)
        return result
