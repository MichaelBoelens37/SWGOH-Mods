# SWGOH Mod Tracker

Shows swgoh.gg's recommended mods for every Star Wars: Galaxy of Heroes character, lets you check off who you've modded, search by mod (e.g. "Health set, Cross, Potency primary"), and flags characters whose recommendation changed since you modded them.

**Live app: https://michaelboelens37.github.io/SWGOH-Mods/**

Stack: Vue 3 + Vuetify (GitHub Pages) -> FastAPI (Render) -> MongoDB Atlas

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
# terminal 1: API on http://localhost:8000
.venv/bin/uvicorn backend.main:app --reload
```

```bash
# terminal 2: UI on http://localhost:5173
npm --prefix frontend run dev
```

```bash
# tests
.venv/bin/python -m pytest
```

All Python runs from the repo root as modules (`python -m scraper.load_to_db`, `backend.main:app`) so the
`shared/` package is importable everywhere.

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

### Data refresh (scraper → loader)

`.github/workflows/scrape.yml` runs the scraper and loader on GitHub Actions (Actions → Weekly scrape →
Run workflow). It needs the repo **secret** `MONGODB_URI`.

**Status:** manual-only for now. swgoh.gg currently shows a Cloudflare challenge to all scripted traffic, so the
scraper stops at the first 403 by design (it never tries to get past access controls). The current data was
loaded from the last spreadsheet export (`scraper/seed_from_xlsx.py`). When access is restored, uncomment the
`schedule` block in the workflow to run it every Monday.

Same two steps locally (from the repo root, with `MONGODB_URI` in `.env`):

```bash
.venv/bin/python -m scraper.swgoh_scraper --fresh --no-workbook
.venv/bin/python -m scraper.load_to_db --dry-run   # preview what would change
.venv/bin/python -m scraper.load_to_db
```

The loader only bumps a character's `buildVersion` when its sets or the four primaries change, and writes
nothing if more than 10% of characters failed to scrape.

**First real scrape after the spreadsheet seed:** the seed's slugs were guessed from names, so empty the
`characters` collection in Atlas first (Data Explorer → `swgoh.characters` → delete all documents), then load.
After that, delete `scraper/seed_from_xlsx.py`.

## Credits

- Data from [swgoh.gg](https://swgoh.gg).
- Logo adapted from the "Ewok" icon by **Sensible World**, via [Icon-Icons](https://icon-icons.com).
- Fan project, not affiliated with EA, Capital Games or Lucasfilm.
