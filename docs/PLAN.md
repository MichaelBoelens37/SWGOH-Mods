# Build Plan — SWGOH Mod Tracker (PR03)

Work one phase at a time. Each phase ends with: a summary of what was built and why, verification steps
Michael runs himself, and a git commit. Don't start the next phase until he says go.

Deadline: **TBD** (check the "end" attribute on the PR03 submission slab in Apollo). Phases 0–7 are the
graded app; Phase 8 is optional.

---

## Phase 0 — Repo scaffold & local "hello" in every layer
**Goal:** every piece runs locally, nothing real yet. Confirm tooling works before writing logic.

- [ ] Create folders per CLAUDE.md layout; `__init__.py` in `shared/`, `scraper/`, `backend/`
- [ ] Root `.gitignore` (`.venv/`, `__pycache__/`, `.env`, `node_modules/`, `dist/`, `scraper/.work/`, `.DS_Store`)
- [ ] `backend/requirements.txt` (fastapi, uvicorn[standard], pymongo, python-dotenv; dev: pytest, httpx, mongomock)
- [ ] `scraper/requirements.txt` (requests, beautifulsoup4, openpyxl, pymongo, python-dotenv)
- [ ] Root `.venv`, install both requirement files
- [ ] `backend/main.py` with `GET /api/health` → run `uvicorn backend.main:app --reload`, open `http://localhost:8000/docs`
- [ ] Scaffold `frontend/` (Vite + Vue 3 + Vuetify 3 + `vite-plugin-vuetify`, axios); render one styled `<v-btn>`
      that calls `/api/health` and shows the result → proves frontend → backend works (introduce CORS here and
      explain the error he'd see without it)
- [ ] `.env.example` for backend and frontend; root `README.md` with run commands
- [ ] Explain: what each config file does, why Python runs as modules from the root, what Vite does vs Uvicorn

**Verify:** `/docs` loads; Vue page shows a Vuetify button; clicking it shows `{"status":"ok"}`; DevTools
Network tab shows the request to :8000 with status 200 and an `access-control-allow-origin` response header.

**Commit:** `chore: scaffold frontend, backend, and shared packages`

---

## Phase 1 — Shared rules + data pipeline into Atlas
**Goal:** the database holds every character with versioned builds; change detection proven by tests.

- [ ] **Manual (Michael):** create Atlas free cluster, DB user, Network Access `0.0.0.0/0`, copy connection
      string into local `.env` as `MONGODB_URI` (walk him through it; explain why `0.0.0.0/0` here)
- [ ] `shared/mods.py`: constants + `fingerprint()` + helper to normalize stat names (ARCHITECTURE §3)
- [ ] Scraper changes (ARCHITECTURE §4 "Required scraper changes"): `--fresh`, optional workbook, `.work/` dir,
      import shared constants — preserve all rate-limit/403 behavior
- [ ] `scraper/load_to_db.py` implementing the decision table + abort guard + `meta.scrape` + `active=false`
- [ ] pytest: fingerprint (order-insensitive sets, incomplete → None), every row of the decision table,
      abort guard, Avg Speed/tag changes NOT bumping version
- [ ] Get data: if Michael has a recent `scrape_results.json`, use it; otherwise run
      `python -m scraper.swgoh_scraper --only chopper,aayla-secura,b2-super-battle-droid --no-workbook` first,
      then the full roster (~20 min)
- [ ] Load into Atlas; then **demo change detection**: edit one character's sets in a copy of the JSON, run the
      loader again, show `buildVersion` 1→2 and the `history` entry in Atlas's Data Explorer

**Verify:** Atlas Data Explorer shows ~343 `characters` docs and a `meta` doc; `pytest` green; the edited-JSON
demo bumps exactly one character.

**Commit:** `feat: shared mod rules, versioned loader with change detection`

---

## Phase 2 — Backend API
**Goal:** every route in ARCHITECTURE §5, validated, tested, explorable at `/docs`.

- [ ] Mongo client via FastAPI lifespan; `db.py` helpers; config from env
- [ ] Routes: health, meta, characters search, profiles create, mods (derived modded/outdated), PUT, DELETE
- [ ] Validation with `Literal`/enums and slug regex; `primary` requires `slot`; primary valid for slot
- [ ] Correct status codes (201/204/400/404/409/422); no stack traces in responses
- [ ] CORS from `ALLOWED_ORIGINS`
- [ ] TestClient + mongomock tests: search filters, profile lifecycle, stamping, outdated derivation after a
      simulated version bump, 404/409/422 cases
- [ ] Explain each route as a full request → validation → query → response flow

**Verify:** in `/docs`: create a profile, PUT a character, GET mods shows it modded; manually bump that
character's `buildVersion` in Atlas → GET mods shows it in `outdated` with old/new builds. Try a bad slot → 422.

**Commit:** `feat: FastAPI routes for search, profiles, and modded status`

---

## Phase 3 — Deploy the backend early
**Goal:** the API works on the internet before any UI depends on it.

- [ ] **Manual (Michael):** push repo to GitHub; create Render Web Service (settings in ARCHITECTURE §7);
      set env vars `MONGODB_URI`, `ALLOWED_ORIGINS`, `PYTHON_VERSION`
- [ ] Verify `https://<service>.onrender.com/docs` works and hits Atlas
- [ ] **Manual:** cron-job.org job pinging `/api/health` every 10 min
- [ ] Explain cold starts, build vs start command, `$PORT`, `0.0.0.0`, where logs live on Render

**Verify:** deployed `/docs` search returns characters; Render logs show requests.

**Commit:** `chore: render deployment config` (+ any fixes)

---

## Phase 4 — Frontend app
**Goal:** the real UI against the deployed (or local) API.

- [ ] `src/api.js` (axios, `VITE_API_URL`), profile bootstrap with localStorage, wake-up overlay
- [ ] Characters table with filters (Set; Slot → dependent Primary; Faction; Tag; Modded status) + name search
- [ ] Optimistic checkbox with rollback + snackbar errors
- [ ] Updated Recommendations panel/tab with badge, old → new display, Re-modded / Dismiss
- [ ] Footer with last data update + swgoh.gg credit; favicon; empty/loading/error states
- [ ] Profile code display/copy (+ "use existing code" if time)
- [ ] Component split explained (what owns state, what's props/emits)

**Verify:** full flow locally against the deployed API: search "Health set + Cross Potency", check characters,
reload page (checks persist), force a version bump in Atlas → character moves to Updated Recommendations.
Console shows zero red errors throughout.

**Commit(s):** per component/feature

---

## Phase 5 — Deploy the frontend to GitHub Pages
- [ ] `vite.config` `base: '/<repo-name>/'`
- [ ] `.github/workflows/deploy-frontend.yml` (ARCHITECTURE §7)
- [ ] **Manual:** Settings → Pages → Source: GitHub Actions; repo variable `VITE_API_URL`; add the
      `https://<user>.github.io` origin to Render's `ALLOWED_ORIGINS`
- [ ] Explain build-time vs runtime env vars, why `base` is needed, reading the Actions log

**Verify:** the github.io URL works in an incognito window (fresh profile, cold server); no console errors.

**Commit:** `ci: deploy frontend to GitHub Pages`

---

## Phase 6 — Weekly scrape workflow
- [ ] `.github/workflows/scrape.yml` (cron + `workflow_dispatch`, secret `MONGODB_URI`, timeout)
- [ ] **Manual:** add repo secret `MONGODB_URI`; trigger "Run workflow" once
- [ ] If Cloudflare 403s the runner: document the local fallback in README (same two commands)

**Verify:** a manual run finishes green and `meta.lastRunAt` updates (footer date changes in the app).

**Commit:** `ci: weekly scrape and load workflow`

---

## Phase 7 — Polish & rubric pass
Go line by line through `docs/RUBRIC.md`:
- [ ] Click every control with DevTools Console open — zero red (use#103)
- [ ] Incognito + cold server test of the live link (use#127)
- [ ] UI clean on laptop and phone widths; clear labels/tooltips so no instructions are needed (use#126, #128)
- [ ] README: what it is, architecture diagram, live link, how to run locally, data credit
- [ ] Final review of security notes (ARCHITECTURE §8)

**Commit:** `docs: readme and polish` → submit the github.io link on Apollo.

---

## Phase 8 — Stretch (optional)
1. My Teams (ARCHITECTURE §9.1)
2. AI advisor (ARCHITECTURE §9.2)
