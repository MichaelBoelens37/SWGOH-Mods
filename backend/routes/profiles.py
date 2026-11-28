"""Anonymous profiles: which characters a user has modded, and against which build version.

A profile stores `modded = {slug: versionModdedAgainst}`. Status is DERIVED on every read:
version == character's current buildVersion -> modded; older -> outdated ("Updated recommendation").
The weekly loader never touches profiles; bumping a character's buildVersion is all it takes.
"""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Path, Response

from backend.db import get_db
from backend.schemas import Build, ModdedStamp, ModsResponse, Outdated, ProfileCreated, ProfileExists

router = APIRouter(prefix="/api/profiles")

# Slugs only ever contain a-z, 0-9 and '-', so `modded.<slug>` is always a safe Mongo field path
# (no '.' to reach into other fields, no '$' to look like an operator).
Slug = Path(pattern=r"^[a-z0-9-]+$", max_length=100)


def now() -> datetime:
    return datetime.now(timezone.utc)


def require_profile(db, profile_id: UUID) -> dict:
    doc = db.profiles.find_one({"_id": str(profile_id)})
    if doc is None:
        raise HTTPException(404, "Profile not found")
    return doc


@router.post("", status_code=201, response_model=ProfileCreated)
def create_profile(db=Depends(get_db)):
    """New anonymous profile. The frontend stores the returned id in localStorage."""
    pid = str(uuid4())                           # random, unguessable: works like a bearer token
    db.profiles.insert_one({"_id": pid, "createdAt": now(), "lastSeenAt": now(), "modded": {}})
    return ProfileCreated(id=pid)


@router.get("/{profile_id}/exists", response_model=ProfileExists)
def profile_exists(profile_id: str = Path(max_length=64), db=Depends(get_db)):
    """Always 200. The frontend checks a stored or typed-in code with this before loading it,
    because browsers log every 404 response as a red console error, and an unknown code is an
    expected situation, not an error. (Malformed codes simply don't exist; the value is only ever
    compared as a plain string, so it can't act as a Mongo operator.)"""
    return ProfileExists(exists=db.profiles.count_documents({"_id": profile_id}, limit=1) > 0)


@router.get("/{profile_id}/mods", response_model=ModsResponse)
def get_mods(profile_id: UUID, db=Depends(get_db)):
    """Split the profile's checked characters into still-current (`modded`) and `outdated`."""
    profile = require_profile(db, profile_id)
    db.profiles.update_one({"_id": profile["_id"]}, {"$set": {"lastSeenAt": now()}})

    marked: dict[str, int] = profile.get("modded") or {}
    chars = {c["_id"]: c for c in db.characters.find({"_id": {"$in": list(marked)}})}
    modded, outdated = [], []
    for slug, version in marked.items():
        c = chars.get(slug)
        if c is None:                            # character deleted from the DB: nothing to show
            continue
        current = c.get("buildVersion", 0)
        if version >= current:                   # > only if the DB was rebuilt; treat as up to date
            modded.append(slug)
            continue
        old = next((h for h in c.get("history") or [] if h.get("version") == version), None)
        outdated.append(Outdated(
            slug=slug, name=c["name"], moddedVersion=version, currentVersion=current,
            changedAt=c.get("changedAt"),
            old=Build(sets=old.get("sets"), primaries=old.get("primaries")) if old else None,
            new=Build(sets=c.get("sets"), primaries=c.get("primaries")),
        ))
    outdated.sort(key=lambda o: o.name.casefold())
    return ModsResponse(modded=sorted(modded), outdated=outdated)


@router.put("/{profile_id}/modded/{slug}", response_model=ModdedStamp)
def mark_modded(profile_id: UUID, slug: str = Slug, db=Depends(get_db)):
    """Mark as modded. No request body: the SERVER stamps the character's current buildVersion,
    so a client can't claim a version that doesn't exist. Re-PUT an outdated one = "Re-modded"."""
    profile = require_profile(db, profile_id)
    char = db.characters.find_one({"_id": slug}, {"buildVersion": 1, "hasBuild": 1})
    if char is None:
        raise HTTPException(404, "Character not found")
    if not char.get("hasBuild"):
        raise HTTPException(409, "This character has no recommended build yet")
    version = char["buildVersion"]
    db.profiles.update_one({"_id": profile["_id"]}, {"$set": {f"modded.{slug}": version}})
    return ModdedStamp(slug=slug, version=version)


@router.delete("/{profile_id}/modded/{slug}", status_code=204)
def unmark_modded(profile_id: UUID, slug: str = Slug, db=Depends(get_db)):
    """Uncheck, or dismiss an outdated entry. Idempotent: deleting something absent is still 204."""
    profile = require_profile(db, profile_id)
    db.profiles.update_one({"_id": profile["_id"]}, {"$unset": {f"modded.{slug}": ""}})
    return Response(status_code=204)
