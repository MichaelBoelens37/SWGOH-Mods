"""Squad endpoints: CRUD + validation. Same setup as test_api.py: real app, mongomock database."""
import mongomock
import pytest
from fastapi.testclient import TestClient

from backend.db import get_db
from backend.main import app
from backend.routes.squads import MAX_SQUADS

SLUGS = ["starkiller", "darth-vader", "jedi-master-kenobi", "rey", "general-skywalker", "mon-mothma"]


@pytest.fixture
def db():
    d = mongomock.MongoClient()["swgoh"]
    d.characters.insert_many([{"_id": s, "name": s.title(), "active": True} for s in SLUGS]
                             + [{"_id": "retired", "name": "Retired", "active": False}])
    return d


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def pid(client):
    return client.post("/api/profiles").json()["id"]


def url(pid, squad_id=""):
    return f"/api/profiles/{pid}/squads" + (f"/{squad_id}" if squad_id else "")


def create(client, pid, name="Starkiller", members=SLUGS[:5]):
    return client.post(url(pid), json={"name": name, "members": members})


def test_new_profile_has_no_squads(client, pid):
    assert client.get(url(pid)).json() == []


def test_create_and_list(client, pid):
    r = create(client, pid, name="  Starkiller  ")
    assert r.status_code == 201
    squad = r.json()
    assert squad["name"] == "Starkiller"                       # whitespace trimmed
    assert squad["members"] == SLUGS[:5]                        # order kept
    assert len(squad["id"]) == 36
    assert client.get(url(pid)).json() == [squad]


def test_update_replaces_name_and_members(client, pid):
    sid = create(client, pid).json()["id"]
    r = client.put(url(pid, sid), json={"name": "Jedi", "members": ["rey", "jedi-master-kenobi"]})
    assert r.status_code == 200 and r.json()["members"] == ["rey", "jedi-master-kenobi"]
    assert client.get(url(pid)).json() == [{"id": sid, "name": "Jedi", "members": ["rey", "jedi-master-kenobi"]}]


def test_update_only_touches_that_squad(client, pid):
    a = create(client, pid, name="A", members=["rey"]).json()["id"]
    create(client, pid, name="B", members=["darth-vader"])
    client.put(url(pid, a), json={"name": "A2", "members": ["starkiller"]})
    assert [(s["name"], s["members"]) for s in client.get(url(pid)).json()] == [("A2", ["starkiller"]), ("B", ["darth-vader"])]


def test_delete_is_idempotent(client, pid):
    sid = create(client, pid).json()["id"]
    assert client.delete(url(pid, sid)).status_code == 204
    assert client.delete(url(pid, sid)).status_code == 204
    assert client.get(url(pid)).json() == []


@pytest.mark.parametrize("members", [[], SLUGS[:6], ["rey", "rey"], ["Not A Slug"], ["$where"]])
def test_invalid_members_are_422(client, pid, members):
    assert create(client, pid, members=members).status_code == 422


@pytest.mark.parametrize("name", ["", "   ", "x" * 41])
def test_invalid_names_are_422(client, pid, name):
    assert create(client, pid, name=name).status_code == 422


def test_unknown_or_retired_character_is_422(client, pid):
    r = create(client, pid, members=["rey", "not-a-character", "retired"])
    assert r.status_code == 422 and "not-a-character" in r.json()["detail"] and "retired" in r.json()["detail"]


def test_update_missing_squad_is_404(client, pid):
    r = client.put(url(pid, "00000000-0000-4000-8000-000000000000"), json={"name": "X", "members": ["rey"]})
    assert r.status_code == 404 and r.json() == {"detail": "Squad not found"}


def test_unknown_profile_is_404(client):
    assert client.get(url("00000000-0000-4000-8000-000000000000")).status_code == 404
    assert create(client, "00000000-0000-4000-8000-000000000000").status_code == 404


def test_squad_limit(client, pid, db):
    db.profiles.update_one({"_id": pid}, {"$set": {"squads": [{"id": f"{i:036d}", "name": "s", "members": ["rey"]} for i in range(MAX_SQUADS)]}})
    assert create(client, pid).status_code == 409


def test_reorder_sets_priority(client, pid):
    a = create(client, pid, name="A", members=["rey"]).json()["id"]
    b = create(client, pid, name="B", members=["starkiller"]).json()["id"]
    c = create(client, pid, name="C", members=["darth-vader"]).json()["id"]
    r = client.put(url(pid, "order"), json={"ids": [c, a, b]})
    assert r.status_code == 200 and [s["name"] for s in r.json()] == ["C", "A", "B"]
    assert [s["name"] for s in client.get(url(pid)).json()] == ["C", "A", "B"]


@pytest.mark.parametrize("ids", [lambda a, b: [a], lambda a, b: [a, b, b], lambda a, b: [a, "nope"], lambda a, b: []])
def test_reorder_must_list_every_squad_once(client, pid, ids):
    a = create(client, pid, name="A", members=["rey"]).json()["id"]
    b = create(client, pid, name="B", members=["starkiller"]).json()["id"]
    assert client.put(url(pid, "order"), json={"ids": ids(a, b)}).status_code == 422
    assert [s["name"] for s in client.get(url(pid)).json()] == ["A", "B"]


def test_profiles_cannot_edit_each_others_squads(client, pid):
    other = client.post("/api/profiles").json()["id"]
    sid = create(client, pid).json()["id"]
    assert client.put(url(other, sid), json={"name": "Hijack", "members": ["rey"]}).status_code == 404
    client.delete(url(other, sid))
    assert client.get(url(pid)).json()[0]["name"] == "Starkiller"
