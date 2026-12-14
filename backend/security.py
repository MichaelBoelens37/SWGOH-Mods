"""Request-level protections: rate limiting and security headers.

Rate limiting (availability): an in-memory sliding-window limiter. Fine for this app because Render runs
one process; with several workers or instances each would keep its own counts (see README security notes).

- Per client: requests are keyed by client IP. Behind Render's proxy that IP comes from X-Forwarded-For,
  which a client can forge, so per-client limits are best-effort.
- Global: profile creation also has an app-wide cap that header forging can't bypass. That's the one
  action that grows the database, so it's what protects the free 512 MB Atlas cluster.

Security headers (defense in depth): nosniff, no referrer, no framing, HSTS, and a locked-down CSP on JSON
responses. /docs is left without CSP because Swagger UI loads its scripts from a CDN.
"""
from __future__ import annotations

import ipaddress
import logging
import time
from collections import OrderedDict, deque
from dataclasses import dataclass
from typing import Callable

from fastapi import Request
from fastapi.responses import JSONResponse

log = logging.getLogger("security")


@dataclass(frozen=True)
class Limit:
    count: int
    window: float  # seconds


@dataclass(frozen=True)
class RateLimits:
    profile_create: Limit = Limit(10, 3600)          # per client: 10 new profiles an hour
    profile_create_global: Limit = Limit(200, 3600)  # whole app: 200 new profiles an hour
    write: Limit = Limit(120, 60)                    # per client: PUT/POST/DELETE
    read: Limit = Limit(600, 60)                     # per client: GET (a page load makes ~5)


class SlidingWindow:
    """Counts events per key within a moving time window. Memory is bounded by `max_keys`:
    the least recently seen key is dropped first, so a flood of fake IPs can't exhaust RAM."""

    def __init__(self, max_keys: int = 10_000, clock: Callable[[], float] = time.monotonic):
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()
        self._max_keys = max_keys
        self._clock = clock

    def hit(self, key: str, limit: Limit) -> float:
        """Record one event. Returns 0 if allowed, else seconds until the next event would be allowed."""
        now = self._clock()
        q = self._hits.get(key)
        if q is None:
            q = self._hits[key] = deque()
            if len(self._hits) > self._max_keys:
                self._hits.popitem(last=False)
        else:
            self._hits.move_to_end(key)
        while q and q[0] <= now - limit.window:
            q.popleft()
        if len(q) >= limit.count:
            return max(1.0, q[0] + limit.window - now)
        q.append(now)
        return 0.0

    def reset(self) -> None:
        self._hits.clear()


def client_ip(request: Request) -> str:
    """Best-effort client address. Render puts the client first in X-Forwarded-For; it can be forged,
    so it's only ever used as a rate-limit key, never for anything that grants access."""
    forwarded = request.headers.get("x-forwarded-for", "")
    first = forwarded.split(",")[0].strip()
    try:
        return str(ipaddress.ip_address(first))
    except ValueError:
        return request.client.host if request.client else "unknown"


def bucket_for(request: Request) -> str | None:
    """Which per-client limit applies. None = not limited (health checks, CORS preflights)."""
    path, method = request.url.path, request.method
    if method == "OPTIONS" or not path.startswith("/api/") or path == "/api/health":
        return None
    if method == "POST" and path == "/api/profiles":
        return "profile_create"
    return "read" if method in ("GET", "HEAD") else "write"


def make_rate_limit_middleware(limiter: SlidingWindow, limits: RateLimits):
    async def rate_limit(request: Request, call_next):
        bucket = bucket_for(request)
        if bucket is not None:
            ip = client_ip(request)
            wait = limiter.hit(f"{bucket}:{ip}", getattr(limits, bucket))
            if not wait and bucket == "profile_create":
                wait = limiter.hit("profile_create:GLOBAL", limits.profile_create_global)
            if wait:
                # No IP in the log line: it's personal data and not needed to spot a flood.
                log.warning("rate_limited bucket=%s path=%s", bucket, request.url.path)
                return JSONResponse({"detail": "Too many requests. Please slow down and try again shortly."},
                                    status_code=429, headers={"Retry-After": str(int(wait + 0.999))})
        return await call_next(request)

    return rate_limit


API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


async def security_headers(request: Request, call_next):
    response = await call_next(request)
    h = response.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("Referrer-Policy", "no-referrer")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")  # ignored over plain http
    path = request.url.path
    if path.startswith("/api/"):
        h.setdefault("Content-Security-Policy", API_CSP)
    if path.startswith("/api/profiles"):
        h.setdefault("Cache-Control", "no-store")  # a checklist shouldn't sit in shared caches
    return response
