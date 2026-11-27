# SWGOH Mod Tracker

Shows swgoh.gg's recommended mods for every Star Wars: Galaxy of Heroes character, lets you check off who you've modded, search by mod (e.g. "Health set, Cross, Potency primary"), and flags characters whose recommendation changed since you modded them.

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

Data from [swgoh.gg](https://swgoh.gg).
