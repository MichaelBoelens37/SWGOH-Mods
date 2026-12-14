"""Mod advisor: a rule-based "expert system" (no external AI).

1. Matching: given a mod someone owns (set + slot + primary), find which of their squad members'
   recommended builds want exactly that mod, in squad-priority order.
2. Quality: score the mod from its dots, color and Speed secondary.
3. Advice: combine both into a verdict (equip / compare / keep / sell), a pick, and a short explanation.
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
    """{score: 0-100, label, estimated} from dots, color and Speed secondary.
    A Speed-primary arrow can't roll a Speed secondary, and its primary IS the speed, so it scores as fast.
    `estimated` is True when the player left out something the score depends on (we used a neutral guess)."""
    dots = DOT_POINTS.get(mod.get("dots"), UNKNOWN_DOTS)
    color = COLOR_POINTS.get(mod.get("color"), UNKNOWN_COLOR)
    speed_arrow = is_speed_arrow(mod)
    speed = 35 if speed_arrow else speed_points(mod.get("speed"))
    score = dots + color + speed
    label = "excellent" if score >= 75 else "good" if score >= 55 else "decent" if score >= 35 else "weak"
    estimated = mod.get("dots") is None or mod.get("color") is None or (mod.get("speed") is None and not speed_arrow)
    return {"score": score, "label": label, "estimated": estimated}


def is_speed_arrow(mod: dict) -> bool:
    return mod.get("slot") == "arrow" and mod.get("primary") == "Speed"


def quality_reason(mod: dict, quality: dict) -> str:
    """One sentence on why the mod rates the way it does, led by Speed (the stat that matters most)."""
    label = quality["label"]
    if is_speed_arrow(mod):
        return f"It's a Speed arrow, which is always in demand, so it rates as {label}."
    s = mod.get("speed")
    if s is None:
        return f"It rates as {label}, but that's a guess until you add its Speed secondary."
    if s == 0:
        return f"It has no Speed secondary, so it rates as {label}."
    grade = "excellent" if s >= 20 else "great" if s >= 15 else "solid" if s >= 10 else "low"
    return f"It has +{s} Speed ({grade}), so it rates as {label}."


def describe_mod(mod: dict) -> str:
    """'Speed cross with a Potency primary', or 'Health square' (square/diamond primaries are fixed)."""
    base = f"{mod['set']} {mod['slot']}"
    return base if mod["slot"] in ("square", "diamond") else f"{base} with a {mod['primary']} primary"


def article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def name_list(people: list[dict], limit: int = 3) -> str:
    """'A', 'A and B', 'A, B and C', 'A, B, C and 2 more'."""
    names = [p["name"] for p in people[:limit]]
    more = len(people) - limit
    if more > 0:
        return ", ".join(names) + f" and {more} more"
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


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
    """Turn the matches and the mod's quality into {verdict, pick, headline, reasons, tip, quality}.
    Verdicts: equip (a squad member needs it), compare (they're all modded; might be an upgrade),
    keep (no squad uses it, but other characters could), sell (nobody worth it)."""
    quality = rate_mod(mod)
    weak = quality["label"] == "weak"
    pick_slug = suggested_pick(candidates)

    if pick_slug:  # someone in a squad still needs it -> equip
        i = next(i for i, c in enumerate(candidates) if c["slug"] == pick_slug)
        pick, skipped = candidates[i], candidates[:i]          # everyone ahead of the pick is already modded
        why = ("'s recommended build changed since you modded them" if pick["status"] == OUTDATED
               else " hasn't been modded yet")
        build = f"Their build calls for the {mod['set']} set" + (
            "." if mod["slot"] in ("square", "diamond") else f" and a {mod['primary']} {mod['slot']}.")
        reasons = [f"{pick['name']}{why}, and {pick['squad']} is your #{pick['squadRank']} priority squad.", build]
        if skipped:
            reasons.append(f"Higher up your list, {name_list(skipped)} already "
                           f"{'has' if len(skipped) == 1 else 'have'} their mods.")
        reasons.append(quality_reason(mod, quality))
        waiting = [c for c in candidates[i + 1:] if c["status"] != MODDED]
        if waiting:
            nxt = waiting[0]
            reasons.append(f"Next in line: {nxt['name']} ({nxt['squad']}, #{nxt['squadRank']}).")
        return {"verdict": "equip", "pick": pick_slug,
                "headline": f"Put it on {pick['name']}" + (" for now." if weak else "."),
                "reasons": reasons, "tip": quality_tip(mod, quality), "quality": quality}

    if candidates:  # everyone in a squad who could use it is already modded
        top = candidates[0]
        done = f"Everyone in your squads who uses it is already modded ({name_list(candidates)})."
        if weak:
            return {"verdict": "sell", "pick": "", "headline": "Sell it.",
                    "reasons": [done, quality_reason(mod, quality) + " It's unlikely to beat what they wear."],
                    "tip": "Selling weak mods frees up inventory space and credits.", "quality": quality}
        return {"verdict": "compare", "pick": top["slug"],
                "headline": f"Compare it with the {mod['slot']} {top['name']} is wearing.",
                "reasons": [done, quality_reason(mod, quality) + " It could still be an upgrade.",
                            f"Start with {top['name']}: {top['squad']} is your #{top['squadRank']} priority squad."],
                "tip": "Compare Speed first: if this mod's Speed is higher, swap it in; if not, sell it.",
                "quality": quality}

    # nobody in any squad uses it
    what = describe_mod(mod)
    none = f"None of your squads' builds use {article(what)} {what}."
    if others and not weak:
        return {"verdict": "keep", "pick": "", "headline": "Keep it for later.",
                "reasons": [none, f"Outside your squads it fits {name_list(others)}."],
                "tip": f"If you don't plan to build {'any of them' if len(others) > 1 else others[0]['name']} soon, "
                       "sell it to free up space.", "quality": quality}
    reasons = [none] + ([quality_reason(mod, quality)] if weak else [])
    return {"verdict": "sell", "pick": "", "headline": "Sell it.", "reasons": reasons,
            "tip": "Selling it frees up inventory space and credits.", "quality": quality}
