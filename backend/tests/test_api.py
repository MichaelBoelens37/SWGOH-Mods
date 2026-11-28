"""API tests: real FastAPI app + routes, fake database (mongomock) swapped in via dependency_overrides.

TestClient is NOT used as a context manager, so the lifespan (which connects to Atlas) never runs.
"""
from datetime import datetime, timezone
from uuid import UUID

import mongomock
import pytest
from fastapi.testclient import TestClient

from backend.db import get_db
from backend.main import app

T0 = datetime(2026, 11, 2, tzinfo=timezone.utc)
T1 = datetime(2026, 11, 9, tzinfo=timezone.utc)
VADER_V1 = {"sets": ["Offense", "Potency"],
            "primaries": {"arrow": "Speed", "triangle": "Crit Damage", "circle": "Health", "cross": "Potency"}}


def char(slug, name, sets, cross="Potency", factions=("Empire",), tags=("Dark Side", "Attacker"), **extra):
    return {"_id": slug, "name": name, "sets": sets,
            "primaries": {"arrow": "Speed", "triangle": "Crit Damage", "circle": "Health", "cross": cross},
            "hasBuild": True, "buildVersion": 1, "history": [], "changedAt": None, "avgSpeed": 280,
            "tags": list(tags), "factions": list(factions), "active": True, "lastScrapedAt": T0} | extra


@pytest.fixture
def db():
    return mongomock.MongoClient()["swgoh"]


@pytest.fixture
def client(db):
    db.characters.insert_many([
        char("darth-vader", "Darth Vader", ["Offense", "Potency"], factions=("Empire", "Sith"),
             tags=("Dark Side", "Attacker", "Leader")),
        char("aayla-secura", "Aayla Secura", ["Health", "Crit Chance", "Crit Chance"],
             factions=("Jedi", "Galactic Republic"), tags=("Light Side", "Attacker")),
        char("barriss-offee", "Barriss Offee", ["Health", "Potency"], cross="Potency",
             factions=("Jedi", "Galactic Republic"), tags=("Light Side", "Healer")),
        char("newbie", "Newbie", None, hasBuild=False, buildVersion=0, primaries=None),
        char("retired", "Retired Guy", ["Speed"], active=False),
    ])
    db.meta.insert_one({"_id": "scrape", "lastRunAt": T0, "stats": {"ok": 4, "no_data": 1}})
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def slugs(r):
    assert r.status_code == 200, r.text
    return [c["slug"] for c in r.json()]


def new_profile(client) -> str:
    r = client.post("/api/profiles")
    assert r.status_code == 201
    return r.json()["id"]


def bump_vader(db, new_sets=("Potency", "Speed")):
    """Simulate the weekly loader finding a new build for Vader."""
    db.characters.update_one({"_id": "darth-vader"}, {
        "$set": {"sets": list(new_sets), "buildVersion": 2, "changedAt": T1},
        "$push": {"history": {"version": 1, **VADER_V1, "replacedAt": T1}},
    })


# --- characters / meta ------------------------------------------------------------------------

def test_list_active_sorted_by_name(client):
    assert slugs(client.get("/api/characters")) == ["aayla-secura", "barriss-offee", "darth-vader", "newbie"]


def test_character_shape(client):
    vader = next(c for c in client.get("/api/characters").json() if c["slug"] == "darth-vader")
    assert vader == {
        "slug": "darth-vader", "name": "Darth Vader", "sets": ["Offense", "Potency"],
        "primaries": VADER_V1["primaries"], "hasBuild": True, "buildVersion": 1, "avgSpeed": 280,
        "tags": ["Dark Side", "Attacker", "Leader"], "factions": ["Empire", "Sith"], "changedAt": None,
    }


def test_filter_by_set(client):
    assert slugs(client.get("/api/characters?set=Health")) == ["aayla-secura", "barriss-offee"]


def test_filter_set_slot_primary_combined(client):
    r = client.get("/api/characters", params={"set": "Health", "slot": "cross", "primary": "Potency"})
    assert slugs(r) == ["aayla-secura", "barriss-offee"]
    r = client.get("/api/characters", params={"set": "Offense", "slot": "cross", "primary": "Potency"})
    assert slugs(r) == ["darth-vader"]


def test_filter_faction_and_tag(client):
    assert slugs(client.get("/api/characters?faction=Jedi")) == ["aayla-secura", "barriss-offee"]
    assert slugs(client.get("/api/characters?tag=Leader")) == ["darth-vader"]
    assert slugs(client.get("/api/characters?faction=Jedi&tag=Healer")) == ["barriss-offee"]


def test_primary_without_slot_is_400(client):
    r = client.get("/api/characters?primary=Potency")
    assert r.status_code == 400 and "slot" in r.json()["detail"]


@pytest.mark.parametrize("qs", ["set=Lightsaber", "slot=square&primary=Offense", "slot=cross&primary=Banana"])
def test_invalid_values_are_422(client, qs):
    assert client.get(f"/api/characters?{qs}").status_code == 422


def test_primary_impossible_for_slot_is_422(client):
    r = client.get("/api/characters?slot=circle&primary=Speed")
    assert r.status_code == 422 and "circle" in r.json()["detail"]


def test_operator_injection_is_ignored(client):
    everyone = slugs(client.get("/api/characters"))
    assert slugs(client.get("/api/characters?set[$ne]=x")) == everyone
    assert slugs(client.get("/api/characters?faction[$ne]=x")) == everyone
    assert slugs(client.get("/api/characters?faction={\"$ne\":\"x\"}")) == []   # treated as a literal name


def test_meta(client):
    assert client.get("/api/meta").json() == {"lastRunAt": "2026-11-02T00:00:00Z",
                                              "stats": {"ok": 4, "no_data": 1}}


def test_meta_before_first_scrape(client, db):
    db.meta.delete_many({})
    assert client.get("/api/meta").json() == {"lastRunAt": None, "stats": {}}


# --- profiles ---------------------------------------------------------------------------------

def test_create_profile(client, db):
    pid = new_profile(client)
    assert UUID(pid).version == 4
    assert db.profiles.find_one({"_id": pid})["modded"] == {}


def test_new_profile_has_nothing(client):
    pid = new_profile(client)
    assert client.get(f"/api/profiles/{pid}/mods").json() == {"modded": [], "outdated": []}


def test_put_stamps_current_version(client, db):
    pid = new_profile(client)
    r = client.put(f"/api/profiles/{pid}/modded/darth-vader")
    assert r.status_code == 200 and r.json() == {"slug": "darth-vader", "version": 1}
    assert db.profiles.find_one({"_id": pid})["modded"] == {"darth-vader": 1}
    assert client.get(f"/api/profiles/{pid}/mods").json() == {"modded": ["darth-vader"], "outdated": []}


def test_build_change_makes_entry_outdated(client, db):
    pid = new_profile(client)
    client.put(f"/api/profiles/{pid}/modded/darth-vader")
    client.put(f"/api/profiles/{pid}/modded/aayla-secura")
    bump_vader(db)

    body = client.get(f"/api/profiles/{pid}/mods").json()
    assert body["modded"] == ["aayla-secura"]
    assert body["outdated"] == [{
        "slug": "darth-vader", "name": "Darth Vader", "moddedVersion": 1, "currentVersion": 2,
        "changedAt": "2026-11-09T00:00:00Z",
        "old": VADER_V1,
        "new": {"sets": ["Potency", "Speed"], "primaries": VADER_V1["primaries"]},
    }]


def test_remod_after_change_clears_outdated(client, db):
    pid = new_profile(client)
    client.put(f"/api/profiles/{pid}/modded/darth-vader")
    bump_vader(db)
    assert client.put(f"/api/profiles/{pid}/modded/darth-vader").json()["version"] == 2
    assert client.get(f"/api/profiles/{pid}/mods").json() == {"modded": ["darth-vader"], "outdated": []}


def test_delete_unchecks_and_is_idempotent(client, db):
    pid = new_profile(client)
    client.put(f"/api/profiles/{pid}/modded/darth-vader")
    assert client.delete(f"/api/profiles/{pid}/modded/darth-vader").status_code == 204
    assert client.delete(f"/api/profiles/{pid}/modded/darth-vader").status_code == 204
    assert db.profiles.find_one({"_id": pid})["modded"] == {}


def test_dismiss_outdated(client, db):
    pid = new_profile(client)
    client.put(f"/api/profiles/{pid}/modded/darth-vader")
    bump_vader(db)
    client.delete(f"/api/profiles/{pid}/modded/darth-vader")
    assert client.get(f"/api/profiles/{pid}/mods").json() == {"modded": [], "outdated": []}


def test_get_mods_bumps_last_seen(client, db):
    pid = new_profile(client)
    db.profiles.update_one({"_id": pid}, {"$set": {"lastSeenAt": T0}})
    client.get(f"/api/profiles/{pid}/mods")
    assert db.profiles.find_one({"_id": pid})["lastSeenAt"].replace(tzinfo=timezone.utc) > T1


def test_put_character_without_build_is_409(client):
    pid = new_profile(client)
    assert client.put(f"/api/profiles/{pid}/modded/newbie").status_code == 409


def test_put_unknown_character_is_404(client):
    pid = new_profile(client)
    r = client.put(f"/api/profiles/{pid}/modded/not-a-character")
    assert r.status_code == 404 and r.json() == {"detail": "Character not found"}


@pytest.mark.parametrize("method,path", [
    ("get", "/mods"), ("put", "/modded/darth-vader"), ("delete", "/modded/darth-vader")])
def test_unknown_profile_is_404(client, method, path):
    r = getattr(client, method)(f"/api/profiles/00000000-0000-4000-8000-000000000000{path}")
    assert r.status_code == 404 and r.json() == {"detail": "Profile not found"}


def test_exists_is_always_200(client):
    pid = new_profile(client)
    assert client.get(f"/api/profiles/{pid}/exists").json() == {"exists": True}
    assert client.get("/api/profiles/00000000-0000-4000-8000-000000000000/exists").json() == {"exists": False}
    r = client.get("/api/profiles/not-a-uuid/exists")
    assert r.status_code == 200 and r.json() == {"exists": False}


def test_malformed_profile_id_is_422(client):
    assert client.get("/api/profiles/not-a-uuid/mods").status_code == 422


@pytest.mark.parametrize("bad_slug", ["Darth.Vader", "$where", "darth%20vader"])
def test_malformed_slug_is_422(client, bad_slug):
    pid = new_profile(client)
    assert client.put(f"/api/profiles/{pid}/modded/{bad_slug}").status_code == 422
    assert client.delete(f"/api/profiles/{pid}/modded/{bad_slug}").status_code == 422
