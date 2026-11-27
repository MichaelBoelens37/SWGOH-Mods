"""Read-only data: the character list (with search filters) and scrape metadata."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.db import get_db
from backend.schemas import Character, Meta
from shared.mods import SLOTS, VALID_PRIMARIES, VALID_SETS

router = APIRouter(prefix="/api")

# Literal[...] turns the shared lists into enums: FastAPI rejects anything else with 422 before
# our code runs, and /docs shows them as dropdowns.
SetName = Literal[tuple(VALID_SETS)]
SlotName = Literal[tuple(SLOTS)]
PrimaryName = Literal[tuple(sorted({p for ps in VALID_PRIMARIES.values() for p in ps}))]


def to_character(doc: dict) -> Character:
    """Mongo document -> API shape (`_id` becomes `slug`)."""
    return Character(
        slug=doc["_id"], name=doc["name"], sets=doc.get("sets"), primaries=doc.get("primaries"),
        hasBuild=doc.get("hasBuild", False), buildVersion=doc.get("buildVersion", 0),
        avgSpeed=doc.get("avgSpeed"), tags=doc.get("tags") or [], factions=doc.get("factions") or [],
        changedAt=doc.get("changedAt"),
    )


@router.get("/characters", response_model=list[Character])
def search_characters(
    mod_set: SetName | None = Query(None, alias="set", description="Characters whose build uses this mod set"),
    slot: SlotName | None = Query(None, description="Mod slot to filter by (requires `primary`)"),
    primary: PrimaryName | None = Query(None, description="Primary stat for `slot`"),
    faction: str | None = Query(None, max_length=60),
    tag: str | None = Query(None, max_length=60),
    db=Depends(get_db),
):
    """All active characters, sorted by name. Filters combine with AND."""
    if primary and not slot:
        raise HTTPException(400, "`primary` requires `slot`")
    if slot and primary and primary not in VALID_PRIMARIES[slot]:
        raise HTTPException(422, f"{primary!r} is not a possible {slot} primary")

    # Built ONLY from validated plain strings. Query params can never be dicts here, so
    # `?set[$ne]=x` is just an unknown param that FastAPI ignores - no operator injection.
    query: dict = {"active": True}
    if mod_set:
        query["sets"] = mod_set                  # array field: matches if the array contains it
    if slot and primary:
        query[f"primaries.{slot}"] = primary     # slot is one of 4 known names, safe in a path
    if faction:
        query["factions"] = faction
    if tag:
        query["tags"] = tag

    docs = db.characters.find(query, {"history": 0})
    return sorted((to_character(d) for d in docs), key=lambda c: c.name.casefold())


@router.get("/meta", response_model=Meta)
def get_meta(db=Depends(get_db)):
    """When the data was last refreshed, and the stats from that run (for the footer)."""
    doc = db.meta.find_one({"_id": "scrape"}) or {}
    return Meta(lastRunAt=doc.get("lastRunAt"), stats=doc.get("stats") or {})
