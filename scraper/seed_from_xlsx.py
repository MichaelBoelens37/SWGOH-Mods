"""TEMPORARY: build a scrape_results-shaped JSON from an old SWGOH_MODS_Completed.xlsx."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path

from openpyxl import load_workbook

from scraper.swgoh_scraper import COLUMNS, SLOTS, TAG_CATEGORIES, WORK_DIR


def guess_slug(name: str) -> str:
    """'Padmé Amidala' -> 'padme-amidala', "Qi'ra" -> 'qira', 'Rey (Jedi Training)' -> 'rey-jedi-training'."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"['\"’`.]", "", s)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def split_list(cell) -> list[str]:
    return [p.strip() for p in str(cell or "").split(",") if p.strip()]


def row_to_unit_and_result(row: dict) -> tuple[dict, dict]:
    name = str(row["Character"]).strip()
    slug = guess_slug(name)
    tags, factions = split_list(row["Tags"]), split_list(row["Factions"])
    # Invert the scraper's split_tags(): tags were "alignment, role[, Leader]".
    unit = {
        "name": name, "slug": slug, "base_id": None,
        "alignment": tags[0] if len(tags) > 0 else None,
        "role": tags[1] if len(tags) > 1 else None,
        "site_tags": [t for t in tags[2:] if t in TAG_CATEGORIES] + factions,
    }
    sets = [row[f"Set {i}"] for i in (1, 2, 3) if row[f"Set {i}"]]
    speed = row["Avg Speed"]
    res = {"name": name, "slug": slug, "page_status": 200,
           "avg_speed": str(speed) if speed is not None else None}
    if sets:
        res.update(build=" + ".join(sets), sets=sets,
                   slots={s: [row[s], None] for s in SLOTS if row[s]})
    else:
        res["build"] = None                      # -> classified "no_data"
    return unit, res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workbook")
    ap.add_argument("--out", default=str(WORK_DIR / "seed_results.json"))
    args = ap.parse_args()

    ws = load_workbook(args.workbook, read_only=True, data_only=True).worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = list(next(rows))[:len(COLUMNS)]
    if header != COLUMNS:
        raise SystemExit(f"Unexpected header: {header}")

    data = {"source": f"spreadsheet seed: {Path(args.workbook).name}", "roster": [], "results": {}}
    for values in rows:
        row = dict(zip(COLUMNS, values))
        if not row["Character"] or not str(row["Character"]).strip():
            continue
        unit, res = row_to_unit_and_result(row)
        if unit["slug"] in data["results"]:
            print(f"WARNING duplicate slug {unit['slug']!r} ({unit['name']}), skipped")
            continue
        data["roster"].append(unit)
        data["results"][unit["slug"]] = res

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(data, indent=1))
    with_build = sum(1 for r in data["results"].values() if r.get("build"))
    print(f"Wrote {args.out}: {len(data['roster'])} characters, {with_build} with builds")


if __name__ == "__main__":
    main()
