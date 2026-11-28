"""Response shapes. FastAPI uses these to (1) drop any field not listed (e.g. Mongo's `history`
or `_id`), (2) serialize datetimes to ISO strings, and (3) document the API at /docs.
Field names are camelCase because that's what the JavaScript frontend reads.
"""
from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel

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
