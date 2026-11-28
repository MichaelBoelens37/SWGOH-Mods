"""Mod domain rules shared by the scraper/loader (writes builds) and the backend (validates queries).

Standard library only, so it can be imported anywhere without extra installs.
Keeping these in one place means "what counts as a build change" can never drift between the
weekly job and the API.
"""
from __future__ import annotations

# Slots whose primary stat varies. Square (Offense) and Diamond (Defense) are fixed in-game.
SLOTS = ["arrow", "triangle", "circle", "cross"]

VALID_SETS = ["Health", "Defense", "Crit Damage", "Crit Chance", "Tenacity", "Offense", "Potency", "Speed"]

VALID_PRIMARIES = {
    "arrow": ["Speed", "Accuracy", "Crit Avoidance", "Health", "Protection", "Offense", "Defense"],
    "triangle": ["Crit Chance", "Crit Damage", "Health", "Protection", "Offense", "Defense"],
    "circle": ["Health", "Protection"],
    "cross": ["Potency", "Tenacity", "Health", "Protection", "Offense", "Defense"],
}

# All six mod slots, in the in-game order. Square and diamond always roll the same primary.
ALL_SLOTS = ["square", "arrow", "diamond", "triangle", "circle", "cross"]
FIXED_PRIMARIES = {"square": "Offense", "diamond": "Defense"}


def primaries_for_slot(slot: str) -> list[str]:
    """Every primary a mod in this slot can have (used to validate a mod someone describes)."""
    if slot in FIXED_PRIMARIES:
        return [FIXED_PRIMARIES[slot]]
    return VALID_PRIMARIES.get(slot, [])


# swgoh.gg says "Critical …"; the app (and the old spreadsheet) says "Crit …".
STAT_RENAME = {
    "Critical Damage": "Crit Damage",
    "Critical Chance": "Crit Chance",
    "Critical Avoidance": "Crit Avoidance",
}


def normalize_stat(name: str | None) -> str | None:
    """'Critical Damage' -> 'Crit Damage'; anything else passes through unchanged."""
    if name is None:
        return None
    name = name.strip()
    return STAT_RENAME.get(name, name)


def fingerprint(sets: list[str] | None, primaries: dict | None) -> dict | None:
    """The ONLY thing that defines a build: the sets (order-insensitive, duplicates kept) and the
    four variable primaries. Returns None if the build is incomplete — an incomplete build is never
    treated as a change.
    """
    if not sets or not primaries or any(primaries.get(s) is None for s in SLOTS):
        return None
    return {"sets": sorted(sets), "primaries": {s: primaries[s] for s in SLOTS}}


def unknown_values(sets: list[str] | None, primaries: dict | None) -> list[str]:
    """Values not in our known lists. The scraped data is the source of truth, so callers should
    log these as warnings (our lists may be out of date), not reject the data.
    """
    problems = [f"set {s!r}" for s in (sets or []) if s not in VALID_SETS]
    for slot in SLOTS:
        v = (primaries or {}).get(slot)
        if v is not None and v not in VALID_PRIMARIES[slot]:
            problems.append(f"{slot} primary {v!r}")
    return problems


def describe_build(sets: list[str] | None, primaries: dict | None) -> str:
    """Short human-readable build, e.g. 'Offense+Potency [Speed/Crit Damage/Health/Potency]'."""
    if not sets:
        return "(no build)"
    prims = "/".join(str((primaries or {}).get(s)) for s in SLOTS)
    return f"{'+'.join(sets)} [{prims}]"
