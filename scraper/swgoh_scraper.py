"""Scrape swgoh.gg's recommended mods for every character.

Run from the repo root (so `shared` is importable):
    python -m scraper.swgoh_scraper --only chopper,aayla-secura --no-workbook   # quick test
    python -m scraper.swgoh_scraper --fresh --no-workbook                        # weekly full run
Cache, checkpoint (scrape_results.json) and log live in scraper/.work/ regardless of cwd.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import logging
import re
import sys
import time
from collections import Counter
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from openpyxl import load_workbook

from shared.mods import SLOTS as SHARED_SLOTS, STAT_RENAME

WORK_DIR = Path(__file__).resolve().parent / ".work"   # git-ignored; cache, checkpoint, log

BASE = "https://swgoh.gg"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (personal SWGOH mod reference sheet; low-rate scraper)",
    "Accept-Language": "en-US,en;q=0.9",
}
COLUMNS = ["Character", "Set 1", "Set 2", "Set 3", "Arrow", "Triangle",
           "Circle", "Cross", "Modded", "Avg Speed", "Tags", "Factions"]
SLOTS = [s.capitalize() for s in SHARED_SLOTS]   # swgoh.gg / workbook spelling: "Arrow", ...
TAG_CATEGORIES = {"Leader"}
NAME_ALIASES = {"Eigth Brother": "Eighth Brother"}

log = logging.getLogger("swgoh")


# HTTP
class Fetcher:
    def __init__(self, delay: float, timeout: float, retries: int, cache_dir: Path | None,
                 cache_hours: float):
        self.delay, self.timeout, self.retries = delay, timeout, retries
        self.cache_dir, self.cache_secs = cache_dir, cache_hours * 3600
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self._last = 0.0
        if cache_dir:
            cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, url: str) -> Path | None:
        if not self.cache_dir:
            return None
        return self.cache_dir / (hashlib.sha1(url.encode()).hexdigest() + ".cache")

    def get(self, path: str) -> tuple[int | str, str | None]:
        url = BASE + path
        cp = self._cache_path(url)
        if cp and cp.exists() and time.time() - cp.stat().st_mtime < self.cache_secs:
            return 200, cp.read_text(encoding="utf-8")
        backoff = 2.0
        for attempt in range(1, self.retries + 1):
            wait = self.delay - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            try:
                r = self.session.get(url, timeout=self.timeout)
            except requests.RequestException as e:
                log.warning("GET %s failed (%s), attempt %d/%d", path, e, attempt, self.retries)
                time.sleep(backoff); backoff *= 2
                continue
            if r.status_code == 200:
                if cp:
                    cp.write_text(r.text, encoding="utf-8")
                return 200, r.text
            if r.status_code == 404:
                return 404, None
            if r.status_code in (403,):
                log.error("GET %s returned 403 - access refused; not retrying", path)
                return 403, None
            if r.status_code == 429 or r.status_code >= 500:
                ra = r.headers.get("Retry-After")
                sleep_for = float(ra) if ra and ra.isdigit() else backoff
                log.warning("GET %s -> %d, backing off %.0fs", path, r.status_code, sleep_for)
                time.sleep(sleep_for); backoff *= 2
                continue
            return r.status_code, None
        return "failed", None


# parsing
def _t(el) -> str | None:
    return re.sub(r"\s+", " ", el.get_text()).strip() if el is not None else None


def parse_set_name(name: str | None) -> list[str] | None:
    """'Double Crit Chance + Potency' -> ['Crit Chance', 'Crit Chance', 'Potency']"""
    if not name:
        return None
    out: list[str] = []
    for part in (p.strip() for p in name.split(" + ")):
        m = re.match(r"^(Double|Triple) (.+)$", part)
        if m:
            out += [m.group(2)] * (2 if m.group(1) == "Double" else 3)
        else:
            out.append(part)
    return out


def parse_roster(directory_html: str, api_json: list[dict]) -> list[dict]:
    soup = BeautifulSoup(directory_html, "html.parser")
    api_by_slug = {re.sub(r"^.*/units/|/$", "", c["url"]): c for c in api_json}
    roster, seen = [], set()
    for card in soup.select("[data-unit-name]"):
        a = card.select_one('a[href*="/units/"]')
        if not a:
            continue
        slug = re.sub(r"^/units/|/$", "", a["href"].split("?")[0])
        if slug in seen:
            continue
        seen.add(slug)
        api = api_by_slug.get(slug, {})
        tags = [t for t in (card.get("data-unit-tags") or "").split(",") if t]
        roster.append({
            "name": card["data-unit-name"].strip(),
            "slug": slug,
            "base_id": api.get("base_id"),
            "alignment": api.get("alignment"),
            "role": api.get("role"),
            "site_tags": tags,
        })
    return roster


def parse_best_mods(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main") or soup
    out: dict = {}
    ps = main.find_all("p")
    tldr = next((p for p in ps if (_t(p) or "").startswith("TLDR")), None)
    strongs = tldr.find_all("strong") if tldr else []
    out["build"] = _t(strongs[1]) if len(strongs) > 1 else None

    based = next((d for d in main.find_all("div")
                  if re.fullmatch(r"Based on [\d,]+ fully-modded units", _t(d) or "")
                  and len(d.find_all(recursive=False)) <= 1), None)
    out["sample"] = int(re.sub(r"\D", "", _t(based))) if based else None

    def stat_in(root, label):
        for el in root.find_all(["div", "span"]):
            if not el.find(True) and _t(el) == label:
                sib = el.find_next_sibling()
                if sib is None:
                    return None
                leaf = sib.find("span") if sib.find(True) else sib
                return _t(leaf)
        return None

    avg = None
    h = next((h for h in main.find_all("h3") if (_t(h) or "").startswith("Average Stats for")), None)
    if h:
        for sib in h.find_next_siblings():
            if sib.name in ("h3", "hr"):
                break
            avg = avg or stat_in(sib, "Speed")
    out["avg_speed"] = avg

    out["specs"] = []
    for b in main.select(".loadout-specific-card[data-mod-sets-key]"):
        label = b.select_one("span.text-sm") or b
        out["specs"].append([b["data-mod-sets-key"], re.sub(r"\s*[\d.]+%$", "", _t(label))])
    return out


def match_build_key(build: str | None, specs: list[list[str]]) -> str | None:
    want = sorted(parse_set_name(build) or [])
    if not want:
        return None
    for key, name in specs:
        if sorted(parse_set_name(name) or []) == want:
            return key
    return None


def scrape_unit(f: Fetcher, unit: dict) -> dict:
    res = {"name": unit["name"], "slug": unit["slug"]}
    status, html = f.get(f"/units/{unit['slug']}/best-mods/")
    res["page_status"] = status
    if status != 200:
        return res
    res.update(parse_best_mods(html))
    res["sets"] = parse_set_name(res.get("build"))
    res["build_key"] = match_build_key(res.get("build"), res.get("specs", []))
    if res["build_key"]:
        st, body = f.get(f"/units/{unit['slug']}/best-mods/loadout/{res['build_key']}/")
        res["loadout_status"] = st
        if st == 200:
            data = json.loads(body)
            res["slots"] = {s["name"]: [s["best_stat_name"], s["best_percent"]]
                            for s in data["mod_slots"].values()}
            res["build_units"] = data.get("total_units")
    return res


# rows
def classify(res: dict) -> str:
    if res.get("page_status") != 200:
        return "failed"
    if not res.get("build"):
        return "no_data"           # page exists, swgoh.gg shows no mod data for this unit
    if not res.get("slots") or res.get("avg_speed") is None:
        return "partial"
    return "ok"


def split_tags(unit: dict) -> tuple[list[str], list[str]]:
    """(tags, factions): tags = alignment + role (+ Leader); factions = every other site tag."""
    tags = [unit.get("alignment"), unit.get("role")] + [t for t in unit["site_tags"] if t in TAG_CATEGORIES]
    facs = [t for t in unit["site_tags"] if t not in TAG_CATEGORIES]
    return [t for t in tags if t], facs


def to_row(unit: dict, res: dict | None) -> dict:
    row = {c: None for c in COLUMNS}
    row["Character"] = unit["name"]
    tags, facs = split_tags(unit)
    row["Tags"] = ", ".join(tags) or None
    row["Factions"] = ", ".join(facs) or None
    if res and res.get("page_status") == 200:
        sets = res.get("sets") or []
        for i in range(3):
            row[f"Set {i + 1}"] = sets[i] if i < len(sets) else None
        for s in SLOTS:
            v = (res.get("slots") or {}).get(s)
            row[s] = STAT_RENAME.get(v[0], v[0]) if v else None
        sp = res.get("avg_speed")
        row["Avg Speed"] = int(sp.replace(",", "")) if sp and re.fullmatch(r"[\d,]+", sp) else None
    return row


# workbook
def norm(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "")).strip().casefold()


def write_workbook(template: Path, out: Path, roster: list[dict], results: dict) -> dict:
    wb = load_workbook(template)
    ws = wb.worksheets[0]
    header = [ws.cell(1, i + 1).value for i in range(12)]
    if header != COLUMNS:
        raise SystemExit(f"Template header mismatch: {header}")

    existing = {}
    for r in range(2, ws.max_row + 1):
        name = ws.cell(r, 1).value
        if name:
            name = NAME_ALIASES.get(name.strip(), name)
            existing[norm(name)] = {c: ws.cell(r, i + 1).value for i, c in enumerate(COLUMNS)}

    rows, stats = [], Counter()
    for unit in roster:
        res = results.get(unit["slug"])
        new = to_row(unit, res)
        old = existing.pop(norm(unit["name"]), None)
        status = classify(res) if res else "failed"
        stats[status] += 1
        if old:
            new["Modded"] = old["Modded"] if isinstance(old["Modded"], bool) else bool(old["Modded"])
            if status == "failed":       # never blank out good data because of a fetch error
                new = {**old, "Character": unit["name"], "Tags": new["Tags"] or old["Tags"],
                       "Factions": new["Factions"] or old["Factions"]}
        else:
            new["Modded"] = False
            stats["new"] += 1
        rows.append(new)
    for name, old in existing.items():   # in the old sheet but no longer on swgoh.gg's roster
        old["Character"] = (old["Character"] or "").strip()
        rows.append(old); stats["kept_not_on_site"] += 1

    rows.sort(key=lambda r: r["Character"].casefold())

    # capture row-2 styles so new rows match the template body formatting
    body_style = [copy.copy(ws.cell(2, i + 1)._style) for i in range(12)]
    old_max = ws.max_row
    for r in range(2, max(old_max, len(rows) + 1) + 1):
        for i in range(ws.max_column):
            ws.cell(r, i + 1).value = None
    for r, row in enumerate(rows, start=2):
        for i, col in enumerate(COLUMNS):
            c = ws.cell(r, i + 1)
            c.value = row[col]
            c._style = copy.copy(body_style[i])
    last = len(rows) + 1
    for t in ws.tables.values():
        t.ref = f"A1:L{last}"
    for dv in ws.data_validations.dataValidation:
        col = str(dv.sqref).split(":")[0].rstrip("0123456789")
        dv.sqref = type(dv.sqref)(f"{col}2:{col}{last}")
    wb.save(out)
    return dict(stats, total_rows=len(rows))


# main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--template", default="SWGOH MODS.xlsx")
    ap.add_argument("--out", default="SWGOH_MODS_Completed.xlsx")
    ap.add_argument("--checkpoint", default=str(WORK_DIR / "scrape_results.json"))
    ap.add_argument("--cache-dir", default=str(WORK_DIR / "cache"))
    ap.add_argument("--cache-hours", type=float, default=12)
    ap.add_argument("--delay", type=float, default=1.5, help="seconds between requests")
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--retries", type=int, default=4)
    ap.add_argument("--only", help="comma-separated slugs to scrape (testing)")
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--from-json", help="skip scraping; build workbook from a results JSON")
    ap.add_argument("--fresh", action="store_true",
                    help="ignore previous checkpoint results and re-scrape every unit (weekly runs)")
    ap.add_argument("--no-workbook", action="store_true", help="skip writing the Excel workbook")
    args = ap.parse_args()

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(WORK_DIR / "scrape.log")])

    f = Fetcher(args.delay, args.timeout, args.retries, Path(args.cache_dir), args.cache_hours)
    ckpt = Path(args.from_json or args.checkpoint)
    data = json.loads(ckpt.read_text()) if ckpt.exists() else {"roster": None, "results": {}}
    if args.fresh and not args.from_json:
        # Without this, a re-run skips every unit already "ok" and the weekly refresh does nothing.
        data["results"] = {}

    if not args.from_json or not data.get("roster"):
        s1, html = f.get("/characters/")
        s2, api = f.get("/api/characters/")
        if s1 != 200 or s2 != 200:
            sys.exit(f"Could not load roster (directory {s1}, api {s2})")
        data["roster"] = parse_roster(html, json.loads(api))
        log.info("Roster: %d characters", len(data["roster"]))

    if not args.from_json:
        todo = data["roster"]
        if args.only:
            want = set(args.only.split(","))
            todo = [u for u in todo if u["slug"] in want]
        elif args.retry_failed:
            todo = [u for u in todo if classify(data["results"].get(u["slug"], {})) in ("failed", "partial")]
        else:
            todo = [u for u in todo if classify(data["results"].get(u["slug"], {})) in ("failed", "partial")
                    or u["slug"] not in data["results"]]
        for i, unit in enumerate(todo, 1):
            res = scrape_unit(f, unit)
            data["results"][unit["slug"]] = res
            log.info("[%d/%d] %-35s %s  %s", i, len(todo), unit["name"], classify(res), res.get("build"))
            ckpt.write_text(json.dumps(data, indent=1))     # checkpoint after every unit

    if args.no_workbook:
        return
    if not Path(args.template).exists():
        log.info("Template %s not found; skipping workbook (results are in %s)", args.template, ckpt)
        return
    stats = write_workbook(Path(args.template), Path(args.out), data["roster"], data["results"])
    log.info("Workbook written to %s: %s", args.out, stats)


if __name__ == "__main__":
    main()
