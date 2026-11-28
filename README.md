# SWGOH Mod Tracker

Shows swgoh.gg's recommended mods for every Star Wars: Galaxy of Heroes character, lets you check off who you've modded, search by mod (e.g. "Health set, Cross, Potency primary"), and flags characters whose recommendation changed since you modded them.

**Live app: https://michaelboelens37.github.io/SWGOH-Mods/**

## Features

- **Every character's recommended build:** mod sets plus the arrow / triangle / circle / cross primaries, with average speed, tags and factions.
- **Search by mod:** filter by set, by slot + primary (e.g. Potency on cross), by faction and by role; name search is instant.
- **Modded checklist:** check off characters you've modded. No account needed; your checklist is tied to an anonymous profile code you can copy to another device.
- **Updated recommendations:** when a build changes after you modded a character, it moves to its own tab showing *old → new* with the differences highlighted. Mark it re-modded or dismiss it.
- **Squads:** save lineups of up to 5 characters (e.g. Starkiller, your GAC defense) and see each squad's progress plus exactly which mods every member still needs. Check members off right from the squad.
- Works on phones (card layout + filter sheet) and shows a friendly screen while the free-tier server wakes up.

## How it works

```mermaid
flowchart LR
  subgraph Browser
    UI["Vue 3 + Vuetify app<br/>(GitHub Pages)"]
  end
  UI -- "HTTPS / JSON" --> API["FastAPI<br/>(Render)"]
  API -- pymongo --> DB[("MongoDB Atlas<br/>characters · profiles · meta")]
  SRC["swgoh.gg scraper or<br/>spreadsheet export"] --> LOAD["load_to_db.py<br/>(change detection)"] --> DB
  CRON["cron-job.org"] -. "pings /api/health every 10 min" .-> API
```

| Piece | Runs on | Job |
|---|---|---|
| `frontend/` | Your browser (static files on GitHub Pages) | UI, filters, optimistic checkboxes, remembers your profile code |
| `backend/` | Render (Python) | Validates every request, queries Mongo, decides *modded* vs *outdated* |
| MongoDB Atlas | Atlas free cluster | Characters (with build history), profiles, last-refresh info |
| `scraper/` | GitHub Actions or locally | Gets recommendations, versions any build changes, loads them into Atlas |
| `shared/` | Imported by backend **and** loader | One definition of slots, sets, primaries and what counts as a build change |

**Version tracking.** Only the mod sets and the four primaries define a *build*. Each character has a `buildVersion` that
goes up only when that build changes (speed or faction changes don't count), and the old build is kept in `history`.
Your profile stores `{character: version you modded against}`. On every load the API compares the two: same version
means *modded*, older means *updated recommendation*. The data refresh never has to touch anyone's profile.

## API

Base path `/api` (interactive docs at `/docs` on the backend).

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Liveness check (no DB call) |
| GET | `/meta` | When data was last refreshed + stats |
| GET | `/characters?set=&slot=&primary=&faction=&tag=` | Active characters, filters AND together (400/422 on invalid input) |
| POST | `/profiles` | Create an anonymous profile → `{id}` |
| GET | `/profiles/{id}/exists` | `{exists: bool}`, always 200 |
| GET | `/profiles/{id}/mods` | `{modded: [slug], outdated: [old→new builds]}` |
| PUT | `/profiles/{id}/modded/{slug}` | Mark modded; the server stamps the current build version |
| DELETE | `/profiles/{id}/modded/{slug}` | Unmark / dismiss (idempotent, 204) |
| GET | `/profiles/{id}/squads` | The profile's squads |
| POST | `/profiles/{id}/squads` | Create `{name, members}` (1–5 unique, real characters; max 30 squads) |
| PUT | `/profiles/{id}/squads/{squadId}` | Rename / change members |
| DELETE | `/profiles/{id}/squads/{squadId}` | Delete (idempotent, 204) |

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
.venv/bin/pip install -r backend/requirements.txt -r scraper/requirements.txt
npm --prefix frontend install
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

79 tests: the build fingerprint rules, every row of the loader's change-detection table (including the abort
guard and "speed changes are not a build change"), and every API route and error case, including squad
validation and one profile not being able to edit another's squads. Tests use
[mongomock](https://github.com/mongomock/mongomock), so they never touch Atlas.

## Deployment

### Frontend (GitHub Pages)

`.github/workflows/deploy-frontend.yml` builds `frontend/` and publishes `frontend/dist` to GitHub Pages on
every push to `main` that touches `frontend/` (or manually: Actions → Deploy frontend → Run workflow).

- Repo Settings → Pages → Source: **GitHub Actions**.
- Repo variable `VITE_API_URL` (Settings → Secrets and variables → Actions → Variables) = the Render URL.
  It is baked into the JavaScript at build time and is public by design; never put secrets in `VITE_*`.
- `vite.config.js` sets `base: '/SWGOH-Mods/'` for builds because Pages serves the site under the repo name.
- The Pages origin (`https://michaelboelens37.github.io`) must be in the backend's `ALLOWED_ORIGINS`.

### Backend (Render web service)

| Setting | Value |
|---|---|
| Language | Python 3 |
| Branch | `main` (auto-deploys on every push) |
| Root Directory | *(blank: repo root, so `shared/` is importable)* |
| Build Command | `pip install -r backend/requirements.txt` |
| Start Command | `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/api/health` |
| Instance Type | Free |

Environment variables (set in Render, never committed):

| Variable | Value |
|---|---|
| `MONGODB_URI` | Atlas connection string |
| `ALLOWED_ORIGINS` | Comma-separated frontend origins, e.g. `http://localhost:5173,https://<user>.github.io` |
| `PYTHON_VERSION` | `3.12.10` |

The free instance sleeps after 15 minutes idle. A cron-job.org job requests `/api/health` every 10 minutes
to keep it awake (one always-on free service fits in Render's 750 free hours/month).

### Database (MongoDB Atlas)

Free M0 cluster, database `swgoh`. Network Access allows `0.0.0.0/0` because Render and GitHub Actions have no
fixed IPs; the credentials in the connection string are the security boundary.

### Data refresh

**Current method: spreadsheet export.** swgoh.gg currently shows a Cloudflare challenge to all scripted
traffic, so the scraper stops at the first 403 by design (it never tries to get past access controls). Until
that changes, data is refreshed from an updated `SWGOH_MODS_Completed.xlsx`:

```bash
.venv/bin/python -m scraper.seed_from_xlsx "path/to/SWGOH_MODS_Completed.xlsx" --out scraper/.work/seed_results.json
.venv/bin/python -m scraper.load_to_db --input scraper/.work/seed_results.json --dry-run   # preview changes
.venv/bin/python -m scraper.load_to_db --input scraper/.work/seed_results.json
```

**Scraper (when swgoh.gg allows it):** `.github/workflows/scrape.yml` runs the scraper and loader on GitHub
Actions (Actions → Weekly scrape → Run workflow; needs the repo **secret** `MONGODB_URI`). Uncomment its
`schedule` block to run every Monday. Locally:

```bash
.venv/bin/python -m scraper.swgoh_scraper --fresh --no-workbook
.venv/bin/python -m scraper.load_to_db
```

Either way, the loader only bumps a character's `buildVersion` when its sets or the four primaries change, and
writes nothing if more than 10% of characters failed. The spreadsheet's character IDs are generated from names;
before the first load from the real scraper, empty the `characters` collection so swgoh.gg's own IDs replace them.

## Security notes

- Secrets live only in `.env` (git-ignored), Render's environment settings and a GitHub Actions secret.
- Every query and path parameter is validated (enums for set/slot/primary, a pattern for character IDs), and
  Mongo filters are built only from validated plain strings, so `?set[$ne]=x`-style operator injection can't happen.
- Database errors are logged on the server and returned as a generic 503; no stack traces reach the browser.
- CORS only allows the GitHub Pages origin (and localhost for development).
- No personal data is stored. Profile codes are random UUIDs; scraped text is rendered with Vue's auto-escaping
  (no `v-html`).

## Credits

- Data from [swgoh.gg](https://swgoh.gg).
- Logo adapted from the "Ewok" icon by **Sensible World**, via [Icon-Icons](https://icon-icons.com).
- Fan project, not affiliated with EA, Capital Games or Lucasfilm.
