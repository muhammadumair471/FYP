"""Single-process development limits. Add shared limits before scaling."""

from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request

from app.auth.security import digest

_lock = Lock()
_buckets: dict[str, tuple[float, int]] = {}


def throttle(request: Request, email: str):
    host = request.client.host if request.client else "unknown"
    now = monotonic()
    with _lock:
        if len(_buckets) > 10000:
            for key in [k for k, v in _buckets.items() if v[0] <= now]:
                del _buckets[key]
        for key, limit in ((host, 60), (digest(email), 10)):
            end, count = _buckets.get(key, (now + 60, 0))
            if end <= now:
                end, count = now + 60, 0
            if count >= limit or (key not in _buckets and len(_buckets) > 10000):
                raise HTTPException(429, headers={"Retry-After": "60"})
            _buckets[key] = (end, count + 1)
