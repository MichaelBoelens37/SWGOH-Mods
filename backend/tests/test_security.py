"""Rate limiting + security headers."""
import mongomock
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from backend.db import get_db
from backend.main import app
from backend.security import Limit, SlidingWindow, bucket_for, client_ip


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


# --- sliding window -------------------------------------------------------------------------------

def test_allows_up_to_limit_then_blocks_with_retry_after():
    clock = FakeClock()
    w = SlidingWindow(clock=clock)
    limit = Limit(3, 60)
    assert [w.hit("k", limit) for _ in range(3)] == [0, 0, 0]
    wait = w.hit("k", limit)
    assert 59 <= wait <= 60
    clock.t += 61                                   # window has passed
    assert w.hit("k", limit) == 0


def test_keys_are_independent():
    w = SlidingWindow(clock=FakeClock())
    limit = Limit(1, 60)
    assert w.hit("a", limit) == 0 and w.hit("b", limit) == 0
    assert w.hit("a", limit) > 0


def test_memory_is_bounded_under_key_flood():
    w = SlidingWindow(max_keys=100, clock=FakeClock())
    for i in range(10_000):
        w.hit(f"fake-ip-{i}", Limit(5, 60))
    assert len(w._hits) == 100


# --- request classification ---------------------------------------------------------------------

def make_request(method="GET", path="/api/characters", headers=None, client=("1.2.3.4", 1)):
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "method": method, "path": path, "headers": raw, "client": client, "query_string": b""})


@pytest.mark.parametrize("method,path,bucket", [
    ("GET", "/api/characters", "read"),
    ("POST", "/api/profiles", "profile_create"),
    ("PUT", "/api/profiles/x/modded/y", "write"),
    ("DELETE", "/api/profiles/x/squads/y", "write"),
    ("GET", "/api/health", None),
    ("OPTIONS", "/api/profiles", None),
    ("GET", "/docs", None),
])
def test_bucket_for(method, path, bucket):
    assert bucket_for(make_request(method, path)) == bucket


def test_client_ip_prefers_valid_forwarded_for():
    assert client_ip(make_request(headers={"X-Forwarded-For": "203.0.113.9, 10.0.0.1"})) == "203.0.113.9"
    assert client_ip(make_request(headers={"X-Forwarded-For": "not-an-ip"})) == "1.2.3.4"   # junk ignored
    assert client_ip(make_request()) == "1.2.3.4"


# --- end to end through the real app -------------------------------------------------------------

@pytest.fixture
def client():
    db = mongomock.MongoClient()["swgoh"]
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_profile_creation_is_limited_per_client(client):
    for _ in range(10):
        assert client.post("/api/profiles").status_code == 201
    r = client.post("/api/profiles", headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"   # readable by the browser
    assert "slow down" in r.json()["detail"]


def test_global_cap_applies_even_with_different_client_ips(client):
    app.state.limiter._hits.clear()
    for i in range(200):
        assert client.post("/api/profiles", headers={"X-Forwarded-For": f"198.51.100.{i % 250}"}).status_code == 201
    r = client.post("/api/profiles", headers={"X-Forwarded-For": "192.0.2.77"})
    assert r.status_code == 429


def test_health_is_never_limited(client):
    for _ in range(700):
        assert client.get("/api/health").status_code == 200


def test_security_headers(client):
    h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["referrer-policy"] == "no-referrer"
    assert h["x-frame-options"] == "DENY"
    assert "max-age=" in h["strict-transport-security"]
    assert "default-src 'none'" in h["content-security-policy"]
    pid = client.post("/api/profiles").json()["id"]
    assert client.get(f"/api/profiles/{pid}/exists").headers["cache-control"] == "no-store"
    assert "content-security-policy" not in client.get("/docs").headers   # Swagger UI needs its CDN scripts
