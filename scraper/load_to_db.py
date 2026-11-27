"""Load scraper output into MongoDB, versioning each character's build.

Run from the repo root after a scrape:
    python -m scraper.load_to_db              # writes to Atlas (MONGODB_URI from .env)
    python -m scraper.load_to_db --dry-run    # report what would change, write nothing

Rules (docs/ARCHITECTURE.md §4): only sets + the four variable primaries define a build; a
different build bumps `buildVersion` and pushes the old build onto `history`. Failed/partial/no-data
scrapes never touch an existing build. If more than 10% of the roster failed, nothing is written and
the process exits 1 (so a scheduled GitHub Actions run shows red).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient, UpdateOne

from scraper.swgoh_scraper import WORK_DIR, classify, split_tags
from shared.mods import SLOTS, describe_build, fingerprint, normalize_stat, unknown_values

DB_NAME = "swgoh"
ABORT_RATIO = 0.10

log = logging.getLogger("loader")


class AbortLoad(Exception):
    """Raised when the scrape looks too broken to trust; nothing has been written."""


# Turning one scrape result into our shape

def extract_build(res: dict | None) -> tuple[list[str] | None, dict | None]:
    """Scraper result -> (sets in swgoh.gg's order, {slot: primary}) with stat names normalized."""
    if not res:
        return None, None
    sets = [normalize_stat(s) for s in (res.get("sets") or [])] or None
    primaries = {}
    for name, val in (res.get("slots") or {}).items():
        slot = name.strip().lower()             # "Arrow" -> "arrow"; square/diamond are ignored
        if slot in SLOTS and val:
            primaries[slot] = normalize_stat(val[0])
    return sets, primaries or None


def parse_speed(sp) -> int | None:
    if isinstance(sp, int):
        return sp
    return int(sp.replace(",", "")) if isinstance(sp, str) and re.fullmatch(r"[\d,]+", sp) else None


def effective_status(res: dict | None) -> str:
    """The scraper's classify(), plus: an 'ok' result missing any of the 4 primaries is 'partial'."""
    if not res:
        return "failed"                          # unit on the roster but never scraped
    status = classify(res)
    if status == "ok" and fingerprint(*extract_build(res)) is None:
        return "partial"
    return status


def check_abort(stats: Counter, total: int) -> None:
    if total == 0:
        raise AbortLoad("roster is empty")
    bad = stats["failed"] + stats["partial"]
    if bad / total > ABORT_RATIO:
        raise AbortLoad(f"{bad}/{total} units failed or partial (> {ABORT_RATIO:.0%})")


# The decision table

def plan_character(old: dict | None, unit: dict, res: dict | None, status: str,
                   now: datetime) -> tuple[dict, str | None]:
    """Return (fields to $set on the character doc, event) for one roster unit.

    event is "new" (first time we see it, with a build), "changed" (build differs -> version bump),
    "first_build" (had no build, now has one -> version bump but nobody could have modded it), or None.
    """
    tags, factions = split_tags(unit)
    fields: dict = {"name": unit["name"], "active": True}
    if unit.get("base_id"):
        fields["baseId"] = unit["base_id"]
    if tags or old is None:
        fields["tags"] = tags
    if factions or old is None:
        fields["factions"] = factions
    if status != "failed":
        fields["lastScrapedAt"] = now
    speed = parse_speed((res or {}).get("avg_speed"))
    if speed is not None:
        fields["avgSpeed"] = speed

    sets, primaries = extract_build(res) if status == "ok" else (None, None)
    new_fp = fingerprint(sets, primaries)

    if old is None:                              # first time we've seen this character
        fields.update(sets=None, primaries=None, hasBuild=False, buildVersion=0,
                      history=[], changedAt=None)
        fields.setdefault("avgSpeed", None)
        fields.setdefault("baseId", None)
        if new_fp:
            fields.update(sets=sets, primaries=primaries, hasBuild=True, buildVersion=1)
            return fields, "new"
        return fields, None

    if new_fp is None:                           # failed / partial / no_data: leave the build alone
        return fields, None

    old_fp = fingerprint(old.get("sets"), old.get("primaries"))
    version = old.get("buildVersion", 0)

    if old_fp is None:                           # had no build before -> first build, not a "change"
        fields.update(sets=sets, primaries=primaries, hasBuild=True, buildVersion=version + 1)
        return fields, "first_build"

    if old_fp == new_fp:                         # same build (maybe sets listed in a new order)
        fields["sets"] = sets
        return fields, None

    fields.update(                               # real change
        sets=sets, primaries=primaries, hasBuild=True, buildVersion=version + 1, changedAt=now,
        history=list(old.get("history") or []) + [{
            "version": version, "sets": old.get("sets"), "primaries": old.get("primaries"),
            "replacedAt": now,
        }],
    )
    return fields, "changed"


# Putting it together

def load(db, data: dict, now: datetime | None = None, dry_run: bool = False) -> Counter:
    """Apply one scrape (`{"roster": [...], "results": {slug: res}}`) to `db`. Returns stats.
    Raises AbortLoad before any write if the scrape looks broken.
    """
    roster = data.get("roster") or []
    results = data.get("results") or {}
    statuses = {u["slug"]: effective_status(results.get(u["slug"])) for u in roster}
    stats = Counter(statuses.values())
    check_abort(stats, len(roster))              # guard runs before we even read the DB

    now = now or datetime.now(timezone.utc)
    existing = {d["_id"]: d for d in db.characters.find({})}
    ops = []
    for unit in roster:
        slug, res, status = unit["slug"], results.get(unit["slug"]), statuses[unit["slug"]]
        if status == "ok":
            for problem in unknown_values(*extract_build(res)):
                log.warning("%s: unknown %s (check shared/mods.py lists)", slug, problem)
        old = existing.get(slug)
        fields, event = plan_character(old, unit, res, status, now)
        if event:
            stats[event] += 1
        if event == "changed":
            log.info("%s: %s -> %s (v%d -> v%d)", slug,
                     describe_build(old.get("sets"), old.get("primaries")),
                     describe_build(fields["sets"], fields["primaries"]),
                     old.get("buildVersion", 0), fields["buildVersion"])
        ops.append(UpdateOne({"_id": slug}, {"$set": fields}, upsert=True))

    on_roster = {u["slug"] for u in roster}
    gone = [slug for slug, d in existing.items() if slug not in on_roster and d.get("active", True)]
    stats["inactive"] = len(gone)

    if dry_run:
        log.info("Dry run - nothing written")
        return stats
    if ops:
        db.characters.bulk_write(ops, ordered=False)
    if gone:
        db.characters.update_many({"_id": {"$in": gone}}, {"$set": {"active": False}})
    db.meta.update_one({"_id": "scrape"},
                       {"$set": {"lastRunAt": now, "stats": dict(stats)}}, upsert=True)
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description="Load scrape_results.json into MongoDB")
    ap.add_argument("--input", default=str(WORK_DIR / "scrape_results.json"))
    ap.add_argument("--dry-run", action="store_true", help="report changes without writing")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    path = Path(args.input)
    if not path.exists():
        sys.exit(f"{path} not found - run the scraper first (python -m scraper.swgoh_scraper)")
    data = json.loads(path.read_text())

    load_dotenv()
    uri = os.getenv("MONGODB_URI")
    if not uri:
        sys.exit("MONGODB_URI is not set - add it to .env at the repo root")
    client = MongoClient(uri, serverSelectionTimeoutMS=15_000)
    try:
        stats = load(client[DB_NAME], data, dry_run=args.dry_run)
    except AbortLoad as e:
        log.error("ABORTED, nothing written: %s", e)
        sys.exit(1)
    finally:
        client.close()
    log.info("Done: %s", dict(stats))


if __name__ == "__main__":
    main()
