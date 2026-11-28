"""Response shapes. FastAPI uses these to (1) drop any field not listed (e.g. Mongo's `history`
or `_id`), (2) serialize datetimes to ISO strings, and (3) document the API at /docs.
Field names are camelCase because that's what the JavaScript frontend reads.
"""
from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

# Mongo stores UTC but returns timezone-less datetimes. Serialized as-is ("2026-11-27T22:12:59"),
# JavaScript's Date would read them as LOCAL time. Tagging them UTC makes the JSON end in "Z".
UtcDatetime = Annotated[
    datetime, AfterValidator(lambda d: d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d)
]


class Build(BaseModel):
    sets: list[str] | None
    primaries: dict[str, str] | None


class Character(BaseModel):
    slug: str
    name: str
    sets: list[str] | None
    primaries: dict[str, str] | None
    hasBuild: bool
    buildVersion: int
    avgSpeed: int | None
    tags: list[str]
    factions: list[str]
    changedAt: UtcDatetime | None


class Meta(BaseModel):
    lastRunAt: UtcDatetime | None
    stats: dict[str, int]


class ProfileCreated(BaseModel):
    id: str


class ProfileExists(BaseModel):
    exists: bool


class Outdated(BaseModel):
    slug: str
    name: str
    moddedVersion: int
    currentVersion: int
    changedAt: UtcDatetime | None
    old: Build | None          # None only if the history entry is missing (shouldn't happen)
    new: Build


class ModsResponse(BaseModel):
    modded: list[str]
    outdated: list[Outdated]


class ModdedStamp(BaseModel):
    slug: str
    version: int


# ---- squads ----------------------------------------------------------------------------------
SQUAD_SIZE = 5  # squads in GAC / Territory Wars are 5 characters

SlugStr = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+$", max_length=100)]
SquadName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


def _unique(members: list[str]) -> list[str]:
    if len(set(members)) != len(members):
        raise ValueError("a character can only be in a squad once")
    return members


class SquadIn(BaseModel):
    """Request body for creating or editing a squad. Order is kept (leader first, if you like)."""
    name: SquadName
    members: Annotated[list[SlugStr], Field(min_length=1, max_length=SQUAD_SIZE), AfterValidator(_unique)]


class Squad(SquadIn):
    id: str
