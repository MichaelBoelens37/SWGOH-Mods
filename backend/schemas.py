"""Response shapes. FastAPI uses these to (1) drop any field not listed (e.g. Mongo's `history`
or `_id`), (2) serialize datetimes to ISO strings, and (3) document the API at /docs.
Field names are camelCase because that's what the JavaScript frontend reads.
"""
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from shared.mods import ALL_SLOTS, VALID_SETS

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


class SquadOrder(BaseModel):
    """New priority order: every squad id once, most important first."""
    ids: Annotated[list[str], Field(max_length=100)]


# ---- mod advisor -----------------------------------------------------------------------------
class AdvisorRequest(BaseModel):
    """A mod the player owns. set/slot/primary are required; dots, color and Speed sharpen the advice."""
    set: Literal[tuple(VALID_SETS)]
    slot: Literal[tuple(ALL_SLOTS)]
    primary: Annotated[str, StringConstraints(max_length=40)]
    dots: Annotated[int, Field(ge=1, le=6)] | None = None
    color: Literal["grey", "green", "blue", "purple", "gold"] | None = None
    speed: Annotated[int, Field(ge=0, le=40)] | None = None  # Speed secondary (0 = it has none)


class Candidate(BaseModel):
    slug: str
    name: str
    squad: str
    squadRank: int
    status: Literal["needs", "outdated", "modded"]
    alsoIn: list[str]


class OtherCharacter(BaseModel):
    slug: str
    name: str


class ModQuality(BaseModel):
    score: int  # 0-100
    label: Literal["excellent", "good", "decent", "weak"]
    estimated: bool  # True when dots, color or Speed was left out and we guessed


class Advice(BaseModel):
    verdict: Literal["equip", "compare", "keep", "sell"]
    pick: str  # slug of a candidate, or "" when nobody should get it
    headline: str
    reasons: list[str]
    tip: str
    quality: ModQuality


class AdvisorResponse(BaseModel):
    candidates: list[Candidate]   # squad members whose build wants this mod, in priority order
    others: list[OtherCharacter]  # characters outside any squad who could use it
    advice: Advice
