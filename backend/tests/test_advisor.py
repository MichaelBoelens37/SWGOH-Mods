"""Mod advisor: matching, quality rating, the advice rules, and the endpoint."""
import mongomock
import pytest
from fastapi.testclient import TestClient

from backend import advisor
from backend.db import get_db
from backend.main import app

P = lambda a, t, c, x: {"arrow": a, "triangle": t, "circle": c, "cross": x}  # noqa: E731
CHARS = [
    {"_id": "vader", "name": "Darth Vader", "sets": ["Speed", "Potency"], "primaries": P("Speed", "Crit Damage", "Protection", "Potency"), "buildVersion": 2},
    {"_id": "piett", "name": "Admiral Piett", "sets": ["Speed", "Health"], "primaries": P("Speed", "Crit Damage", "Protection", "Potency"), "buildVersion": 1},
    {"_id": "rex", "name": "Captain Rex", "sets": ["Speed", "Health"], "primaries": P("Speed", "Crit Damage", "Health", "Potency"), "buildVersion": 1},
    {"_id": "rey", "name": "Rey", "sets": ["Offense", "Health"], "primaries": P("Health", "Health", "Health", "Health"), "buildVersion": 1},
    {"_id": "thrawn", "name": "Grand Admiral Thrawn", "sets": ["Speed", "Health"], "primaries": P("Speed", "Protection", "Protection", "Protection"), "buildVersion": 1},
    {"_id": "nobuild", "name": "New Guy", "sets": None, "primaries": None, "buildVersion": 0, "hasBuild": False},
]
for c in CHARS:
    c.setdefault("hasBuild", True)
    c["active"] = True
BY_SLUG = {c["_id"]: c for c in CHARS}
SQUADS = [  # priority order: Empire is #1
    {"id": "s1", "name": "Empire", "members": ["vader", "piett", "thrawn"]},
    {"id": "s2", "name": "Rebels", "members": ["rex", "piett", "rey"]},
]
CROSS = {"set": "Speed", "slot": "cross", "primary": "Potency"}


def cands(modded=None, squads=SQUADS, mod=CROSS):
    return advisor.find_candidates(mod["set"], mod["slot"], mod["primary"], squads, BY_SLUG, modded or {})


# --- matching -----------------------------------------------------------------------------------

def test_matches_set_and_variable_primary_in_priority_order():
    c = cands()
    assert [x["slug"] for x in c] == ["vader", "piett", "rex"]          # thrawn: cross is Protection
    assert [x["squadRank"] for x in c] == [1, 1, 2]


def test_character_in_two_squads_listed_once_under_higher_priority():
    piett = next(x for x in cands() if x["slug"] == "piett")
    assert piett["squad"] == "Empire" and piett["alsoIn"] == ["Rebels"]


def test_square_and_diamond_only_need_the_set():
    square = {"set": "Health", "slot": "square", "primary": "Offense"}
    assert [x["slug"] for x in cands(mod=square)] == ["piett", "thrawn", "rex", "rey"]


def test_statuses_and_suggested_pick():
    c = cands({"vader": 1, "piett": 1})  # vader modded at v1 but is now v2 -> outdated
    assert {x["slug"]: x["status"] for x in c} == {"vader": "outdated", "piett": "modded", "rex": "needs"}
    assert advisor.suggested_pick(c) == "vader"


def test_others_outside_squads():
    assert advisor.others_outside_squads("Speed", "cross", "Potency", [SQUADS[0]], BY_SLUG, {}) == [{"slug": "rex", "name": "Captain Rex"}]


# --- quality rating -----------------------------------------------------------------------------

@pytest.mark.parametrize("mod,label", [
    ({**CROSS, "dots": 6, "color": "gold", "speed": 20}, "excellent"),
    ({**CROSS, "dots": 5, "color": "gold", "speed": 14}, "good"),
    ({**CROSS, "dots": 5, "color": "blue", "speed": 0}, "decent"),
    ({**CROSS, "dots": 4, "color": "grey", "speed": 0}, "weak"),
    ({**CROSS}, "decent"),                                               # nothing known -> middle of the road
    ({"set": "Speed", "slot": "arrow", "primary": "Speed", "dots": 5, "color": "grey"}, "good"),  # speed arrow
])
def test_rate_mod(mod, label):
    assert advisor.rate_mod(mod)["label"] == label


def test_describe_mod():
    assert advisor.describe_mod({**CROSS, "dots": 5, "color": "gold"}) == "5-dot gold Speed cross (Potency)"
    assert advisor.describe_mod({"set": "Health", "slot": "square", "primary": "Offense"}) == "Health square"


# --- advice rules -------------------------------------------------------------------------------

def test_equip_highest_priority_member_who_needs_it():
    mod = {**CROSS, "dots": 5, "color": "gold", "speed": 14}
    a = advisor.write_advice(mod, cands({"piett": 1}), [])
    assert a["verdict"] == "equip" and a["pick"] == "vader" and a["headline"] == "Put it on Darth Vader."
    assert "Empire, your #1 priority squad" in a["reasons"][0]
    assert a["reasons"][-1] == "Next in line: Captain Rex (Rebels, #2)."   # piett is already modded


def test_outdated_pick_explains_rebuild():
    a = advisor.write_advice({**CROSS, "dots": 5}, cands({"vader": 1}), [])
    assert a["pick"] == "vader" and "changed since you modded" in a["reasons"][1]


def test_weak_mod_is_a_placeholder():
    a = advisor.write_advice({**CROSS, "dots": 4, "color": "grey", "speed": 0}, cands(), [])
    assert a["verdict"] == "equip" and a["headline"].endswith("for now.") and "placeholder" in a["tip"]


def test_excellent_5_dot_suggests_slicing():
    a = advisor.write_advice({**CROSS, "dots": 5, "color": "gold", "speed": 20}, cands(), [])
    assert "slicing to 6 dots" in a["tip"]


ALL_MODDED = {"vader": 2, "piett": 1, "rex": 1}


def test_everyone_modded_good_mod_means_compare():
    a = advisor.write_advice({**CROSS, "dots": 5, "color": "gold", "speed": 15}, cands(ALL_MODDED), [])
    assert a["verdict"] == "compare" and a["pick"] == "vader" and "Compare Speed first" in a["tip"]


def test_everyone_modded_weak_mod_means_sell():
    a = advisor.write_advice({**CROSS, "dots": 3, "color": "grey", "speed": 0}, cands(ALL_MODDED), [])
    assert a["verdict"] == "sell" and a["pick"] == ""


def test_no_squad_uses_it_mentions_others_then_sell():
    tenacity = {"set": "Tenacity", "slot": "cross", "primary": "Tenacity", "dots": 5, "color": "gold"}
    a = advisor.write_advice(tenacity, [], [{"slug": "x", "name": "Hoth Rebel Scout"}])
    assert a["verdict"] == "sell" and "Hoth Rebel Scout" in a["reasons"][1]
    # A weak mod isn't worth keeping for characters outside your squads, so they aren't mentioned.
    assert advisor.write_advice({**tenacity, "dots": 2, "color": "grey", "speed": 0}, [], [{"slug": "x", "name": "Hoth"}])["reasons"] == [
        "None of your squads' recommended builds use a 2-dot grey Tenacity cross (Tenacity)."]


# --- endpoint -----------------------------------------------------------------------------------

@pytest.fixture
def client():
    db = mongomock.MongoClient()["swgoh"]
    db.characters.insert_many([dict(c) for c in CHARS])
    app.dependency_overrides[get_db] = lambda: db
    c = TestClient(app)
    c.db = db
    yield c
    app.dependency_overrides.clear()


def new_profile(client, modded=None):
    pid = client.post("/api/profiles").json()["id"]
    client.db.profiles.update_one({"_id": pid}, {"$set": {"squads": SQUADS, "modded": modded or {}}})
    return pid


def test_endpoint_returns_candidates_and_advice(client):
    pid = new_profile(client)
    r = client.post(f"/api/profiles/{pid}/advisor", json={**CROSS, "dots": 5, "color": "gold", "speed": 12})
    assert r.status_code == 200, r.text
    body = r.json()
    assert [c["slug"] for c in body["candidates"]] == ["vader", "piett", "rex"]
    assert body["advice"]["verdict"] == "equip" and body["advice"]["pick"] == "vader"
    assert body["advice"]["quality"]["label"] == "good"


@pytest.mark.parametrize("mod", [
    {**CROSS, "primary": "Speed"},              # cross can't be Speed
    {**CROSS, "slot": "square", "primary": "Speed"},
    {**CROSS, "set": "Lightsaber"},
    {**CROSS, "dots": 7},
    {**CROSS, "speed": 41},
])
def test_invalid_mods_are_422(client, mod):
    pid = new_profile(client)
    assert client.post(f"/api/profiles/{pid}/advisor", json=mod).status_code == 422


def test_unknown_profile_is_404(client):
    assert client.post("/api/profiles/00000000-0000-4000-8000-000000000000/advisor", json=CROSS).status_code == 404
