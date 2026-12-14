# SWGOH Mod Tracker

Shows recommended mods for every Star Wars: Galaxy of Heroes character based on the top 1000 Kyber GAC players. Lets you check off who you've modded, search by mod (e.g. "Health set, Cross, Potency primary"), and flags characters whose recommendation changed since you modded them.

**Live app: https://michaelboelens37.github.io/SWGOH-Mods/**

## Features

- **Every character's recommended build:** mod sets plus the arrow / triangle / circle / cross primaries, with average speed, tags and factions.
- **Search by mod:** filter by set, by slot + primary, by faction and by role; name search is instant.
- **Modded checklist:** check off characters you've modded. No account needed; your checklist is tied to an anonymous profile code you can copy to another device.
- **Updated recommendations:** when a build changes after you modded a character, it moves to its own tab showing *old → new* with the differences highlighted. Mark it re-modded or dismiss it.
- **Squads:** save lineups of up to 5 characters and see each squad's progress plus exactly which mods every member still needs. Rank squads by priority (#1 = most important).
- **Mod advisor:** describe a mod you own and it tells you who in your squads should get it (highest priority first), or whether to compare it with what they already wear, keep it for later, or sell it.
- Works on phones (card layout + filter sheet) and shows a friendly screen while the free-tier server wakes up.

**Version tracking.** Only the mod sets and the four primaries define a *build*. Each character has a `buildVersion` that
goes up only when that build changes (speed or faction changes don't count), and the old build is kept in `history`.
Your profile stores `{character: version you modded against}`. On every load the API compares the two: same version
means *modded*, older means *updated recommendation*. The data refresh never has to touch anyone's profile.

## Project layout

```
frontend/   Vue 3 + Vuetify (Vite). src/composables/useTracker.js holds app state; src/components/ the UI
backend/    FastAPI app: main.py, db.py, routes/, schemas.py, tests/
shared/     mods.py: slots, valid sets/primaries, fingerprint() that defines a build
scraper/    swgoh_scraper.py, load_to_db.py (versioning + abort guard), seed_from_xlsx.py, tests/
.github/    deploy-frontend.yml (Pages), scrape.yml (data refresh)
docs/       ARCHITECTURE.md, PLAN.md, RUBRIC.md
```

## Run locally

Prereqs: Python 3.11+, Node 20+.

```bash
# one-time setup (from the repo root)
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r backend/requirements.txt -r backend/requirements-dev.txt -r scraper/requirements.txt
npm --prefix frontend ci
```

Create two git-ignored env files:

| File | Contents |
|---|---|
| `.env` (repo root) | `MONGODB_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/`<br>`ALLOWED_ORIGINS=http://localhost:5173` |
| `frontend/.env.local` | `VITE_API_URL=http://localhost:8000` |

`ALLOWED_ORIGINS` and `VITE_API_URL` default to the values above, so locally only `MONGODB_URI` is required.
Never commit `.env`. `VITE_*` values are built into the public JavaScript, so never put secrets in them.

```bash
# terminal 1: API on http://localhost:8000 (docs at /docs)
.venv/bin/uvicorn backend.main:app --reload
```

```bash
# terminal 2: UI on http://localhost:5173
npm --prefix frontend run dev
```

All Python runs from the repo root as modules (`python -m scraper.load_to_db`, `backend.main:app`) so the
`shared/` package is importable everywhere.

## Tests

```bash
.venv/bin/python -m pytest
```

129 tests: the build fingerprint rules, every row of the loader's change-detection table (including the abort
guard and "speed changes are not a build change"), every API route and error case (including squad validation,
priority order, and one profile not being able to edit another's squads), the mod advisor's matching, quality
rating and advice rules, and the rate limits and security headers. Tests use
[mongomock](https://github.com/mongomock/mongomock), so they never touch Atlas.

## Dependencies

Python dependencies are pinned with hashes, so a tampered or swapped package fails the install instead of
running. Edit the short `requirements.in` files, then regenerate the locks with
[pip-tools](https://pip-tools.readthedocs.io):

```bash
pip-compile --generate-hashes --allow-unsafe --strip-extras backend/requirements.in
pip-compile --generate-hashes --allow-unsafe --strip-extras backend/requirements-dev.in
pip-compile --generate-hashes --allow-unsafe --strip-extras scraper/requirements.in
```

Test tools live in `backend/requirements-dev.txt` and are never installed on Render. Dependabot opens weekly
pull requests for Python, npm and GitHub Actions updates (the Actions are pinned to exact commit SHAs).

## Data refresh

**Current method: spreadsheet export.** swgoh.gg currently shows a Cloudflare challenge to all scripted
traffic, so the scraper stops at the first 403 by design (it never tries to get past access controls). Until
that changes, data is refreshed from an updated `SWGOH_MODS_Completed.xlsx`:

```bash
.venv/bin/python -m scraper.seed_from_xlsx "path/to/SWGOH_MODS_Completed.xlsx" --out scraper/.work/seed_results.json
.venv/bin/python -m scraper.load_to_db --input scraper/.work/seed_results.json --dry-run   # preview changes
.venv/bin/python -m scraper.load_to_db --input scraper/.work/seed_results.json
```

**Automated Scraper (eventually):** `.github/workflows/scrape.yml` runs the scraper and loader on GitHub
Actions (Actions → Weekly scrape → Run workflow; Locally:

```bash
.venv/bin/python -m scraper.swgoh_scraper --fresh --no-workbook
.venv/bin/python -m scraper.load_to_db
```

Either way, the loader only bumps a character's `buildVersion` when its sets or the four primaries change, and
writes nothing if more than 10% of characters failed.


## Credits

- Data from [swgoh.gg](https://swgoh.gg).
- Logo adapted from the "Ewok" icon by **Sensible World**, via [Icon-Icons](https://icon-icons.com).
- Fan project, not affiliated with EA, Capital Games or Lucasfilm.
