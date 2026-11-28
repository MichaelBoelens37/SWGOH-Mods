"""Mod advisor: a rule-based "expert system" (no external AI).

1. Matching: given a mod someone owns (set + slot + primary), find which of their squad members'
   recommended builds want exactly that mod, in squad-priority order.
2. Quality: score the mod from its dots, color and Speed secondary.
3. Advice: combine both into a verdict (equip / compare / sell), a pick, and a short explanation.
"""
from __future__ import annotations

from shared.mods import SLOTS

NEEDS, OUTDATED, MODDED = "needs", "outdated", "modded"


def member_status(slug: str, char: dict, modded: dict[str, int]) -> str:
    """Same rule as GET /mods: no entry = needs mods, older version = build changed, else modded."""
    version = modded.get(slug)
    if version is None:
        return NEEDS
    return MODDED if version >= char.get("buildVersion", 0) else OUTDATED


def build_wants_mod(char: dict, mod_set: str, slot: str, primary: str) -> bool:
    """Does this character's recommended build use this mod?
    The set must be one of its sets; for arrow/triangle/circle/cross the primary must match too.
    Square (always Offense) and diamond (always Defense) only need the set to match."""
    if not char.get("hasBuild") or mod_set not in (char.get("sets") or []):
        return False
    if slot in SLOTS:
        return (char.get("primaries") or {}).get(slot) == primary
    return True


def find_candidates(mod_set: str, slot: str, primary: str, squads: list[dict],
                    chars: dict[str, dict], modded: dict[str, int]) -> list[dict]:
    """Squad members whose build wants this mod, ordered by squad priority (squads[0] = #1), then by
    their position in the squad. A character in several squads is listed once, under its
    highest-priority squad, with the others in `alsoIn`."""
    out: list[dict] = []
    seen: dict[str, dict] = {}
    for rank, squad in enumerate(squads, start=1):
        for slug in squad.get("members") or []:
            if slug in seen:
                seen[slug]["alsoIn"].append(squad["name"])
                continue
            char = chars.get(slug)
            if not char or not build_wants_mod(char, mod_set, slot, primary):
                continue
            entry = {"slug": slug, "name": char["name"], "squad": squad["name"], "squadRank": rank,
                     "status": member_status(slug, char, modded), "alsoIn": []}
            seen[slug] = entry
            out.append(entry)
    return out


def suggested_pick(candidates: list[dict]) -> str | None:
    """Highest-priority candidate that still needs mods (never modded, or build changed)."""
    return next((c["slug"] for c in candidates if c["status"] in (NEEDS, OUTDATED)), None)


def others_outside_squads(mod_set: str, slot: str, primary: str, squads: list[dict],
                          chars: dict[str, dict], modded: dict[str, int], limit: int = 8) -> list[dict]:
    """Characters NOT in any squad whose build wants this mod and who aren't modded yet (for context)."""
    in_squads = {m for s in squads for m in s.get("members") or []}
    hits = [c for slug, c in chars.items()
            if slug not in in_squads and build_wants_mod(c, mod_set, slot, primary)
            and member_status(slug, c, modded) != MODDED]
    hits.sort(key=lambda c: c["name"])
    return [{"slug": c["_id"], "name": c["name"]} for c in hits[:limit]]


# ---- mod quality ----------------------------------------------------------------------------------
# Points out of 100. Speed is weighted most because it's the most valuable secondary in the game.
DOT_POINTS = {6: 40, 5: 30, 4: 15, 3: 5, 2: 5, 1: 5}
COLOR_POINTS = {"gold": 20, "purple": 15, "blue": 10, "green": 5, "grey": 0}
UNKNOWN_DOTS, UNKNOWN_COLOR, UNKNOWN_SPEED = 20, 10, 15  # neutral guesses when the player leaves a field empty


def speed_points(speed: int | None) -> int:
    if speed is None:
        return UNKNOWN_SPEED
    if speed >= 20:
        return 40
    if speed >= 15:
        return 32
    if speed >= 10:
        return 22
    if speed >= 5:
        return 10
    return 5 if speed > 0 else 0


def rate_mod(mod: dict) -> dict:
    """{score: 0-100, label} from dots, color and Speed secondary.
    A Speed-primary arrow can't roll a Speed secondary, and its primary IS the speed, so it scores as fast."""
    dots = DOT_POINTS.get(mod.get("dots"), UNKNOWN_DOTS)
    color = COLOR_POINTS.get(mod.get("color"), UNKNOWN_COLOR)
    speed_arrow = mod.get("slot") == "arrow" and mod.get("primary") == "Speed"
    speed = 35 if speed_arrow else speed_points(mod.get("speed"))
    score = dots + color + speed
    label = "excellent" if score >= 75 else "good" if score >= 55 else "decent" if score >= 35 else "weak"
    return {"score": score, "label": label}


def speed_phrase(mod: dict) -> str:
    if mod.get("slot") == "arrow" and mod.get("primary") == "Speed":
        return "a Speed arrow, which is always in demand"
    s = mod.get("speed")
    if s is None:
        return "an unknown Speed secondary"
    if s == 0:
        return "no Speed secondary"
    return f"+{s} Speed" + (" (excellent)" if s >= 20 else " (great)" if s >= 15 else " (solid)" if s >= 10 else " (low)")


def describe_mod(mod: dict) -> str:
    """'5-dot gold Speed cross (Potency)' - whatever the player told us."""
    parts = [f"{mod['dots']}-dot" if mod.get("dots") else "", mod.get("color") or "", mod["set"], mod["slot"]]
    primary = "" if mod["slot"] in ("square", "diamond") else f" ({mod['primary']})"
    return " ".join(p for p in parts if p) + primary


# ---- advice ---------------------------------------------------------------------------------------
def quality_tip(mod: dict, quality: dict) -> str:
    if quality["label"] == "weak":
        return "Treat it as a placeholder and swap it out when you find a 5-dot mod with a Speed secondary."
    if mod.get("dots") == 5 and quality["label"] == "excellent":
        return "This one is worth leveling to 15 and slicing to 6 dots."
    if mod.get("dots") == 6:
        return "6-dot mods keep their value: level it to 15 if you haven't already."
    return "Level it to 15 before you equip it so the secondaries reveal and upgrade."


def write_advice(mod: dict, candidates: list[dict], others: list[dict]) -> dict:
    """Turn the matches and the mod's quality into {verdict, pick, headline, reasons, tip, quality}."""
    quality = rate_mod(mod)
    what = describe_mod(mod)
    pick_slug = suggested_pick(candidates)

    if pick_slug:  # someone in a squad still needs it -> equip
        pick = next(c for c in candidates if c["slug"] == pick_slug)
        placeholder = quality["label"] == "weak"
        headline = f"Put it on {pick['name']}" + (" for now." if placeholder else ".")
        reasons = [
            f"{pick['name']} is in {pick['squad']}, your #{pick['squadRank']} priority squad.",
            (f"{pick['name']}'s recommended build changed since you modded them, so they need a re-mod."
             if pick["status"] == OUTDATED else
             f"Their recommended build uses the {mod['set']} set" +
             ("." if mod["slot"] in ("square", "diamond") else f" with a {mod['primary']} {mod['slot']}.")),
            f"Your mod has {speed_phrase(mod)}, so it rates as {quality['label']}.",
        ]
        waiting = [c for c in candidates if c["slug"] != pick_slug and c["status"] != MODDED]
        if waiting:
            nxt = waiting[0]
            reasons.append(f"Next in line: {nxt['name']} ({nxt['squad']}, #{nxt['squadRank']}).")
        return {"verdict": "equip", "pick": pick_slug, "headline": headline, "reasons": reasons,
                "tip": quality_tip(mod, quality), "quality": quality}

    if candidates:  # everyone who could use it is already modded
        top = candidates[0]
        names = ", ".join(c["name"] for c in candidates[:3]) + ("…" if len(candidates) > 3 else "")
        if quality["label"] == "weak":
            return {"verdict": "sell", "pick": "", "headline": "Sell it.",
                    "reasons": [f"Everyone in your squads who uses it is already modded ({names}).",
                                f"It rates as weak ({speed_phrase(mod)}), so it's unlikely to beat what they wear."],
                    "tip": "Selling weak mods frees up inventory space and credits.", "quality": quality}
        return {"verdict": "compare", "pick": top["slug"],
                "headline": f"Compare it with the {mod['slot']} {top['name']} is wearing.",
                "reasons": [f"Everyone in your squads who uses it is already modded ({names}).",
                            f"It rates as {quality['label']} ({speed_phrase(mod)}), so it might be an upgrade.",
                            f"Start with {top['name']}: {top['squad']} is your #{top['squadRank']} priority squad."],
                "tip": "Compare Speed first: if this mod's Speed is higher, swap it in; if not, sell it.",
                "quality": quality}

    # nobody in any squad uses it
    article = "an" if what[0].lower() in "aeiou" else "a"
    reasons = [f"None of your squads' recommended builds use {article} {what}."]
    if others and quality["label"] != "weak":
        reasons.append("Outside your squads it would fit " + ", ".join(o["name"] for o in others[:3]) + ".")
        tip = "Keep it if you plan to build one of them; otherwise sell it."
    else:
        tip = "Selling it frees up inventory space and credits."
    return {"verdict": "sell", "pick": "", "headline": "Your squads don't need it.", "reasons": reasons,
            "tip": tip, "quality": quality}
