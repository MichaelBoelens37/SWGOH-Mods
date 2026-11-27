"""Loader change-detection tests. Uses mongomock (an in-memory fake MongoDB), so no Atlas needed."""
from datetime import datetime, timezone

import mongomock
import pytest

from scraper.load_to_db import AbortLoad, effective_status, extract_build, load

T1 = datetime(2026, 11, 2, tzinfo=timezone.utc)
T2 = datetime(2026, 11, 9, tzinfo=timezone.utc)

SLOTS_OK = {"Arrow": ["Speed", 80], "Triangle": ["Critical Damage", 70], "Circle": ["Health", 60],
            "Cross": ["Potency", 50], "Square": ["Offense", 100]}


def unit(slug, tags=("Leader", "Empire"), alignment="Dark Side", role="Attacker"):
    return {"name": slug.replace("-", " ").title(), "slug": slug, "base_id": slug.upper(),
            "alignment": alignment, "role": role, "site_tags": list(tags)}


def ok(build="Offense + Potency", slots=SLOTS_OK, speed="290"):
    from scraper.swgoh_scraper import parse_set_name
    return {"page_status": 200, "build": build, "sets": parse_set_name(build),
            "slots": slots, "avg_speed": speed}


NO_DATA = {"page_status": 200, "build": None}
FAILED = {"page_status": 403}


def scrape(results: dict, roster=None):
    """Build a scraper-shaped payload. roster defaults to the units in results."""
    roster = roster or [unit(s) for s in results]
    return {"roster": roster, "results": results}


def fill(n, **extra):
    """n healthy filler units so ratios in the abort guard are realistic."""
    return {f"filler-{i}": ok() for i in range(n)} | extra


@pytest.fixture
def db():
    return mongomock.MongoClient()["swgoh"]


def get(db, slug):
    return db.characters.find_one({"_id": slug})


# --- extract / classify ---------------------------------------------------------------------

def test_extract_build_normalizes_and_lowercases():
    sets, prims = extract_build(ok())
    assert sets == ["Offense", "Potency"]
    assert prims == {"arrow": "Speed", "triangle": "Crit Damage", "circle": "Health", "cross": "Potency"}


def test_ok_without_all_four_primaries_is_partial():
    slots = {k: v for k, v in SLOTS_OK.items() if k != "Cross"}
    assert effective_status(ok(slots=slots)) == "partial"
    assert effective_status(None) == "failed"


# --- decision table ---------------------------------------------------------------------------

def test_new_character_with_build(db):
    stats = load(db, scrape(fill(20, vader=ok())), now=T1)
    d = get(db, "vader")
    assert d["buildVersion"] == 1 and d["hasBuild"] is True
    assert d["sets"] == ["Offense", "Potency"]
    assert d["primaries"]["triangle"] == "Crit Damage"
    assert d["tags"] == ["Dark Side", "Attacker", "Leader"] and d["factions"] == ["Empire"]
    assert d["avgSpeed"] == 290 and d["active"] is True and d["changedAt"] is None
    assert stats["new"] == 21


def test_new_character_without_data(db):
    load(db, scrape(fill(20, newbie=NO_DATA)), now=T1)
    d = get(db, "newbie")
    assert d["buildVersion"] == 0 and d["hasBuild"] is False and d["sets"] is None


def test_same_build_only_updates_info(db):
    load(db, scrape(fill(20, vader=ok(speed="290"))), now=T1)
    # same build, sets listed in a different order, new speed and tags -> NOT a change
    roster = [unit(s) for s in fill(20)] + [unit("vader", tags=("Leader", "Empire", "Sith"))]
    stats = load(db, scrape(fill(20, vader=ok(build="Potency + Offense", speed="301")), roster), now=T2)
    d = get(db, "vader")
    assert d["buildVersion"] == 1 and d["history"] == [] and d["changedAt"] is None
    assert d["avgSpeed"] == 301 and d["factions"] == ["Empire", "Sith"]
    assert d["sets"] == ["Potency", "Offense"]            # display order follows swgoh.gg
    assert stats["changed"] == 0


def test_changed_build_bumps_version_and_records_history(db):
    load(db, scrape(fill(20, vader=ok())), now=T1)
    stats = load(db, scrape(fill(20, vader=ok(build="Potency + Speed"))), now=T2)
    d = get(db, "vader")
    assert d["buildVersion"] == 2 and d["sets"] == ["Potency", "Speed"]
    assert d["changedAt"].replace(tzinfo=timezone.utc) == T2
    assert len(d["history"]) == 1
    h = d["history"][0]
    assert h["version"] == 1 and h["sets"] == ["Offense", "Potency"] and h["primaries"]["cross"] == "Potency"
    assert stats["changed"] == 1


def test_primary_change_alone_is_a_change(db):
    load(db, scrape(fill(20, vader=ok())), now=T1)
    load(db, scrape(fill(20, vader=ok(slots={**SLOTS_OK, "Cross": ["Tenacity", 40]}))), now=T2)
    assert get(db, "vader")["buildVersion"] == 2


def test_first_build_after_no_data_is_not_a_change(db):
    load(db, scrape(fill(20, newbie=NO_DATA)), now=T1)
    stats = load(db, scrape(fill(20, newbie=ok())), now=T2)
    d = get(db, "newbie")
    assert d["buildVersion"] == 1 and d["hasBuild"] is True
    assert d["history"] == [] and d["changedAt"] is None
    assert stats["changed"] == 0 and stats["first_build"] == 1


@pytest.mark.parametrize("bad", [FAILED, NO_DATA, ok(slots={"Arrow": ["Speed", 1]})])
def test_failed_partial_or_no_data_never_touches_build(db, bad):
    load(db, scrape(fill(20, vader=ok())), now=T1)
    load(db, scrape(fill(20, vader=bad)), now=T2)
    d = get(db, "vader")
    assert d["buildVersion"] == 1 and d["sets"] == ["Offense", "Potency"] and d["hasBuild"] is True


def test_three_versions_keep_full_history(db):
    load(db, scrape(fill(20, vader=ok())), now=T1)
    load(db, scrape(fill(20, vader=ok(build="Speed + Potency"))), now=T2)
    load(db, scrape(fill(20, vader=ok(build="Health + Potency"))), now=T2)
    d = get(db, "vader")
    assert d["buildVersion"] == 3 and [h["version"] for h in d["history"]] == [1, 2]


def test_character_missing_from_roster_becomes_inactive(db):
    load(db, scrape(fill(20, vader=ok())), now=T1)
    stats = load(db, scrape(fill(20)), now=T2)
    d = get(db, "vader")
    assert d["active"] is False and d["buildVersion"] == 1     # kept, not deleted
    assert stats["inactive"] == 1


def test_meta_written(db):
    load(db, scrape(fill(20, newbie=NO_DATA)), now=T1)
    m = db.meta.find_one({"_id": "scrape"})
    assert m["lastRunAt"].replace(tzinfo=timezone.utc) == T1
    assert m["stats"]["ok"] == 20 and m["stats"]["no_data"] == 1


# --- abort guard ------------------------------------------------------------------------------

def test_abort_when_more_than_10_percent_fail(db):
    results = fill(17) | {"a": FAILED, "b": FAILED, "c": ok(slots={})}   # 3/20 = 15%
    with pytest.raises(AbortLoad):
        load(db, scrape(results), now=T1)
    assert db.characters.count_documents({}) == 0 and db.meta.count_documents({}) == 0


def test_exactly_10_percent_is_allowed(db):
    load(db, scrape(fill(18) | {"a": FAILED, "b": FAILED}), now=T1)       # 2/20 = 10%
    assert db.characters.count_documents({}) == 20


def test_roster_units_never_scraped_count_as_failed(db):
    # e.g. a 3-unit --only test run against the full roster must not be loaded
    roster = [unit(f"u{i}") for i in range(30)]
    with pytest.raises(AbortLoad):
        load(db, scrape({"u0": ok()}, roster), now=T1)


def test_abort_on_empty_roster(db):
    with pytest.raises(AbortLoad):
        load(db, {"roster": [], "results": {}}, now=T1)


def test_dry_run_writes_nothing(db):
    stats = load(db, scrape(fill(20)), now=T1, dry_run=True)
    assert stats["new"] == 20 and db.characters.count_documents({}) == 0
