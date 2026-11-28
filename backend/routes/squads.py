"""Squads: named lineups of up to 5 characters, saved inside the user's profile.

Stored as `profile.squads = [{id, name, members: [slug, ...]}]`. Only the lineup is stored; whether each
member is modded / outdated / not modded is derived from the profile's `modded` map, exactly like the
main character list, so squads automatically follow build changes.

The ORDER of the array is the squad's priority (index 0 = #1, most important). The mod advisor uses it
to decide who gets a mod first.
"""
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Path, Response

from backend.db import get_db
from backend.routes.profiles import require_profile
from backend.schemas import Squad, SquadIn, SquadOrder

router = APIRouter(prefix="/api/profiles/{profile_id}/squads")

MAX_SQUADS = 30
SquadId = Path(pattern=r"^[0-9a-f-]{36}$")


def check_members(db, members: list[str]) -> None:
    """422 if any slug isn't a real, active character (so squads can't hold typos or junk)."""
    found = {c["_id"] for c in db.characters.find({"_id": {"$in": members}, "active": True}, {"_id": 1})}
    missing = [m for m in members if m not in found]
    if missing:
        raise HTTPException(422, f"Unknown character: {', '.join(missing)}")


def to_squad(doc: dict) -> Squad:
    return Squad(id=doc["id"], name=doc["name"], members=doc["members"])


@router.get("", response_model=list[Squad])
def list_squads(profile_id: UUID, db=Depends(get_db)):
    """The profile's squads, oldest first."""
    profile = require_profile(db, profile_id)
    return [to_squad(s) for s in profile.get("squads") or []]


@router.post("", status_code=201, response_model=Squad)
def create_squad(body: SquadIn, profile_id: UUID, db=Depends(get_db)):
    profile = require_profile(db, profile_id)
    if len(profile.get("squads") or []) >= MAX_SQUADS:
        raise HTTPException(409, f"You can save up to {MAX_SQUADS} squads")
    check_members(db, body.members)
    squad = {"id": str(uuid4()), "name": body.name, "members": body.members}
    db.profiles.update_one({"_id": profile["_id"]}, {"$push": {"squads": squad}})
    return to_squad(squad)


# Registered BEFORE "/{squad_id}" on purpose: FastAPI tries routes in order and doesn't fall through after
# a validation error, so "order" must not reach the squad-id route first.
@router.put("/order", response_model=list[Squad])
def reorder_squads(body: SquadOrder, profile_id: UUID, db=Depends(get_db)):
    """Set squad priority. `ids` must list every squad exactly once, most important first."""
    profile = require_profile(db, profile_id)
    by_id = {s["id"]: s for s in profile.get("squads") or []}
    if sorted(body.ids) != sorted(by_id):
        raise HTTPException(422, "ids must contain each of your squads exactly once")
    ordered = [by_id[i] for i in body.ids]
    db.profiles.update_one({"_id": profile["_id"]}, {"$set": {"squads": ordered}})
    return [to_squad(s) for s in ordered]


@router.put("/{squad_id}", response_model=Squad)
def update_squad(body: SquadIn, profile_id: UUID, squad_id: str = SquadId, db=Depends(get_db)):
    """Rename and/or change members (the whole lineup is replaced)."""
    profile = require_profile(db, profile_id)
    check_members(db, body.members)
    # `squads.$` = "the array element the filter matched": edits just that squad in place.
    result = db.profiles.update_one(
        {"_id": profile["_id"], "squads.id": squad_id},
        {"$set": {"squads.$.name": body.name, "squads.$.members": body.members}},
    )
    if result.matched_count == 0:
        raise HTTPException(404, "Squad not found")
    return Squad(id=squad_id, name=body.name, members=body.members)


@router.delete("/{squad_id}", status_code=204)
def delete_squad(profile_id: UUID, squad_id: str = SquadId, db=Depends(get_db)):
    """Idempotent: deleting a squad that's already gone is still 204."""
    profile = require_profile(db, profile_id)
    db.profiles.update_one({"_id": profile["_id"]}, {"$pull": {"squads": {"id": squad_id}}})
    return Response(status_code=204)
