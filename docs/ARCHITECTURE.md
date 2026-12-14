# Architecture — SWGOH Mod Tracker

## 1. System overview

```
                 (weekly, GitHub Actions cron — or run locally)
  swgoh.gg ──► scraper/swgoh_scraper.py ──► scrape_results.json ──► scraper/load_to_db.py ──┐
                                                                                            ▼
  ┌──────────────────────┐   HTTPS/JSON   ┌─────────────────────────┐   pymongo   ┌─────────────────┐
  │ Frontend (browser)   │ ─────────────► │ Backend: FastAPI        │ ──────────► │ MongoDB Atlas   │
  │ Vue 3 + Vuetify      │ ◄───────────── │ on Render               │ ◄────────── │ characters,     │
  │ GitHub Pages         │                │ validation + logic      │             │ profiles, meta  │
  └──────────────────────┘                └─────────────────────────┘             └─────────────────┘
   profileId in localStorage
```

| Piece | Runs where | Responsibility |
|---|---|---|
| Frontend | User's browser (static files served by GitHub Pages) | UI, filters UI, checkbox interaction, rendering API responses, remembering profileId |
| Backend | Render (Python process) | Validating input, querying Mongo, deriving modded/outdated status, stamping versions |
| Database | Atlas | Persistent characters, profiles, scrape metadata |
| Scraper + loader | GitHub Actions runner (or Michael's laptop) | Fetching swgoh.gg, detecting build changes, upserting characters |
| `shared/` | Imported by loader AND backend | Single definition of slots, valid sets/primaries, stat renames, fingerprint/compare |

## 2. Data model (MongoDB, database name `swgoh`)

### `characters`
```js
{
  _id: "darth-vader",                 // swgoh.gg slug
  name: "Darth Vader",
  baseId: "VADER",
  sets: ["Offense", "Potency"],       // swgoh.gg's order (display); compared sorted
  primaries: { arrow: "Speed", triangle: "Crit Damage", circle: "Health", cross: "Potency" },
  hasBuild: true,                     // false when swgoh.gg has no Kyber data (sets/primaries null)
  buildVersion: 3,                    // 0 when no build yet; 1 on first build; +1 per real change
  history: [                          // previous builds, newest last
    { version: 2, sets: [...], primaries: {...}, replacedAt: ISODate }
  ],
  changedAt: ISODate | null,          // when buildVersion last increased due to a change
  avgSpeed: 290,                      // informational only, not part of the build
  tags: ["Dark Side", "Attacker", "Leader"],
  factions: ["Empire", "Sith"],
  active: true,                       // false if no longer on swgoh.gg's roster (kept, not deleted)
  lastScrapedAt: ISODate
}
```

### `profiles`
```js
{
  _id: "6f1c0b0e-…",                  // uuid4 string, created by the server
  createdAt: ISODate,
  lastSeenAt: ISODate,
  modded: { "darth-vader": 2, "aayla-secura": 1 },  // slug -> buildVersion it was modded against
  squads: [                                         // up to 30; each 1–5 unique, active characters
    { id: "uuid", name: "Starkiller", members: ["starkiller", "ahsoka-tano", "..."] }
  ]                                                 // array order = priority (index 0 = #1)
}
```

### `meta`
```js
{ _id: "scrape", lastRunAt: ISODate, stats: { ok: 330, no_data: 10, failed: 3, changed: 4, new: 1 } }
```

Indexes: none needed for ~343 docs. (Optional teaching moment: explain why an index on `sets` or
`primaries.cross` wouldn't matter at this size but would at 1M rows.)

## 3. Mod domain rules (`shared/mods.py`)

```python
SLOTS = ["arrow", "triangle", "circle", "cross"]          # square/diamond primaries are fixed in-game
VALID_SETS = ["Health", "Defense", "Crit Damage", "Crit Chance", "Tenacity", "Offense", "Potency", "Speed"]
VALID_PRIMARIES = {
    "arrow":    ["Speed", "Accuracy", "Crit Avoidance", "Health", "Protection", "Offense", "Defense"],
    "triangle": ["Crit Chance", "Crit Damage", "Health", "Protection", "Offense", "Defense"],
    "circle":   ["Health", "Protection"],
    "cross":    ["Potency", "Tenacity", "Health", "Protection", "Offense", "Defense"],
}
STAT_RENAME = {"Critical Damage": "Crit Damage", "Critical Chance": "Crit Chance",
               "Critical Avoidance": "Crit Avoidance"}
```
(Cross-check these lists against the values actually present in the scraped data; the scraper output is the
source of truth if anything disagrees — log a warning rather than crashing on an unknown value.)

**Fingerprint** — the ONLY thing that defines a build:
```python
def fingerprint(sets, primaries) -> dict | None:
    if not sets or not primaries or any(primaries.get(s) is None for s in SLOTS):
        return None                                    # incomplete -> never a change
    return {"sets": sorted(sets), "primaries": {s: primaries[s] for s in SLOTS}}
```

## 4. Loader / change detection (`scraper/load_to_db.py`)

Input: `scrape_results.json` (`{"roster": [...], "results": {slug: res}}`), produced by the existing scraper.

For each roster unit:
1. Classify with the scraper's `classify(res)` → `ok | partial | no_data | failed`.
2. Build `newSets`, `newPrimaries` (apply STAT_RENAME, lowercase slot keys) → `newFp = fingerprint(...)`.
3. Load existing doc → `oldFp = fingerprint(doc.sets, doc.primaries)`.

| Old | New | Action |
|---|---|---|
| no doc | ok | insert, `buildVersion = 1`, `hasBuild = true`, counts as `new` |
| no doc | no_data | insert, `buildVersion = 0`, `hasBuild = false` |
| fp exists | ok, same fp | update avgSpeed/tags/factions/name/lastScrapedAt only |
| fp exists | ok, **different fp** | push old build to `history`, set new sets/primaries, `buildVersion += 1`, `changedAt = now`, count `changed`, log `"darth-vader: Offense+Potency → Potency+Speed"` |
| fp null (no build) | ok | set build, `buildVersion += 1` (0→1), `hasBuild = true`; NOT a "change" (nobody could have modded it) |
| anything | failed / partial / no_data | leave sets/primaries/version untouched; update tags/factions only if present |
| doc exists | not on roster | `active = false` |

**Abort guard:** before writing anything, if `(failed + partial) / total > 0.10`, print the stats and
`sys.exit(1)` (GitHub Actions marks the run red and emails Michael). Also abort if the roster is empty.
Write `meta.scrape` at the end. Use `bulk_write` with `UpdateOne(..., upsert=True)`.

Order swgoh.gg names sets in can change without the build changing — that's why comparison is sorted while
storage keeps swgoh.gg's order for display.

**Possible future refinement (not now):** if near-tied builds flip-flop weekly, require a new build to win two
consecutive runs before bumping the version.

### Required scraper changes (keep everything else as is)
- Import `SLOTS`/`STAT_RENAME` from `shared.mods` instead of defining them locally where practical.
- Add `--fresh`: ignore existing checkpoint results so a weekly run re-scrapes everyone (currently re-runs skip
  units already `ok`, which would make weekly refreshes a no-op).
- Make the Excel workbook step optional (skip when `--template` file doesn't exist / add `--no-workbook`).
- Keep cache, checkpoint, and log files inside `scraper/.work/` (git-ignored) regardless of cwd.
- Do NOT weaken the 403 handling, delays, or User-Agent honesty.

## 5. API (FastAPI) — base path `/api`

| Method | Path | Request | Success | Errors |
|---|---|---|---|---|
| GET | `/api/health` | — | `200 {"status":"ok"}` (no DB call; used for wake-up) | — |
| GET | `/api/meta` | — | `200 {"lastRunAt": "...", "stats": {...}}` | — |
| GET | `/api/characters` | query: `set`, `slot`, `primary`, `faction`, `tag` (all optional) | `200 [Character]` sorted by name, only `active` | `422` invalid slot/set/primary for slot; `400` `primary` without `slot` |
| POST | `/api/profiles` | — | `201 {"id": "uuid"}` | — |
| GET | `/api/profiles/{id}/exists` | — | `200 {"exists": bool}`, always 200 so the frontend can check a stored/typed code without a red 404 in the console | — |
| GET | `/api/profiles/{id}/mods` | — | `200 {"modded":[slug], "outdated":[Outdated]}` (also bumps `lastSeenAt`) | `404` unknown profile |
| PUT | `/api/profiles/{id}/modded/{slug}` | no body | `200 {"slug":…, "version": n}` — server stamps current `buildVersion` | `404` profile/character; `409` character has no build |
| DELETE | `/api/profiles/{id}/modded/{slug}` | — | `204` (idempotent; also how a user dismisses an outdated entry) | `404` profile |
| GET | `/api/profiles/{id}/squads` | — | `200 [Squad]` | `404` profile |
| POST | `/api/profiles/{id}/squads` | `{name, members}` | `201 Squad` | `404` profile; `409` over 30 squads; `422` name empty/too long, 0 or >5 members, duplicates, unknown character |
| PUT | `/api/profiles/{id}/squads/{squadId}` | `{name, members}` | `200 Squad` (replaces name + lineup) | `404` profile/squad; `422` as above |
| DELETE | `/api/profiles/{id}/squads/{squadId}` | — | `204` (idempotent) | `404` profile |

| PUT | `/api/profiles/{id}/squads/order` | `{ids}` | `200 [Squad]` in the new order | `404` profile; `422` ids aren't exactly the profile's squads |
| POST | `/api/profiles/{id}/advisor` | `{set, slot, primary, dots?, color?, speed?}` | `200 {candidates, others, advice}` | `404` profile; `422` invalid mod (e.g. primary impossible for slot) |

Squad member status (modded / build changed / needs mods) is derived in the browser from the same `GET mods`
response as the main table, so squads need no extra versioning logic.

**Mod advisor (rule-based, no external AI).** `backend/advisor.py` matches the mod against squad members'
recommended builds - same set, and the same primary for the four variable slots; square/diamond primaries are
fixed - in squad-priority order. It rates the mod 0-100 from dots, color and Speed secondary (a Speed-primary
arrow counts as fast), then writes the advice: **equip** on the highest-priority member who needs it (a weak mod
is a placeholder), **compare** if everyone who uses it is already modded, **keep** if no squad uses it but other
characters could and it isn't weak, or **sell** otherwise. The rating is flagged `estimated` when dots, color or
Speed were left out, and the reasons name any higher-priority members that were skipped because they're modded.

Search semantics: all filters AND together. `set=Health` → `{"sets": "Health"}` (array contains).
`slot=cross&primary=Potency` → `{"primaries.cross": "Potency"}`. `faction`/`tag` → array contains.
Text search by name is done client-side (data set is small; instant typing).

`Character` response: `{slug, name, sets, primaries, hasBuild, buildVersion, avgSpeed, tags, factions, changedAt}`.

`Outdated` response:
```js
{ slug, name, moddedVersion: 2, currentVersion: 3, changedAt,
  old: { sets, primaries },   // from history entry where version == moddedVersion
  new: { sets, primaries } }
```

Derivation (backend): for each `slug, v` in `profile.modded`: if `v == character.buildVersion` → modded;
if `v < character.buildVersion` → outdated.

Middleware/config: `CORSMiddleware` with `allow_origins` from env `ALLOWED_ORIGINS` (comma-separated;
production = `https://<github-user>.github.io`, dev = `http://localhost:5173`). One Mongo client created at
startup (lifespan), not per request.

## 6. Frontend

Single page (no router needed; if one is added, use hash history — GitHub Pages 404s on deep-link refresh).

- **Bootstrap:** call `/api/health` on load behind a "Waking up the server…" overlay (Render free tier sleeps
  after 15 min idle and takes ~1 min to wake). Then read `profileId` from localStorage → `GET mods`; on 404 or
  missing → `POST /api/profiles` and save the id.
- **Characters view:** `v-data-table` with name search box, filter selects (Set, Slot → Primary dependent on
  slot, Faction, Tag, Modded/Unmodded/All), columns: modded checkbox, name, sets (chips), arrow/triangle/
  circle/cross, avg speed, tags/factions. Characters without a build show "No data" and a disabled checkbox.
- **Checkbox:** optimistic update → PUT/DELETE → on failure roll back and show a `v-snackbar` error.
- **Updated Recommendations:** tab or panel with a badge count; each entry shows old → new build, "Re-modded"
  (PUT) and "Dismiss" (DELETE) actions.
- **Footer:** "Data from swgoh.gg · last updated <meta.lastRunAt>".
- **Profile code:** show the profile id with a copy button and a "use existing code" field (nice-to-have,
  enables using the same checklist on another device).
- `src/api.js` wraps axios with `baseURL = import.meta.env.VITE_API_URL`.
- Include a favicon (avoid a console 404). Handle every promise (no unhandled rejections).

## 7. Deployment

| What | How |
|---|---|
| Frontend | `.github/workflows/deploy-frontend.yml` on push to `main`: `npm ci && npm run build` in `frontend/` with `VITE_API_URL` from a repo **variable**, upload `frontend/dist` with `actions/upload-pages-artifact`, deploy with `actions/deploy-pages`. Repo Settings → Pages → Source: GitHub Actions. `vite.config` `base: '/<repo-name>/'`. |
| Backend | Render Web Service from the same repo, root directory = repo root. Build: `pip install -r backend/requirements.txt`. Start: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`. Env: `MONGODB_URI`, `ALLOWED_ORIGINS`, `PYTHON_VERSION`. |
| Keep-awake | cron-job.org (free) GET `https://<service>.onrender.com/api/health` every 10 min. One always-on free service fits in Render's 750 free hours/month. |
| Weekly scrape | `.github/workflows/scrape.yml`: `schedule: cron "0 9 * * 1"` + `workflow_dispatch`; setup Python, install `scraper/requirements.txt`, run `python -m scraper.swgoh_scraper --fresh --no-workbook` then `python -m scraper.load_to_db`; `MONGODB_URI` from repo **secret**; `timeout-minutes: 90`. If swgoh.gg/Cloudflare returns 403 from GitHub's IPs, fall back to running the same two commands locally. Note: GitHub disables scheduled workflows in public repos after 60 days of no activity. |
| Atlas | Free cluster; DB user with strong password; Network Access `0.0.0.0/0` (Render free + GitHub Actions have no fixed IPs, so the connection string is the security boundary — never commit it). |

## 8. Security notes (keep proportional)

- Connection string only in Render env + GitHub secret; `.env` git-ignored; `.env.example` committed.
- `VITE_*` values ship to every browser — only the public API URL goes there.
- Profile UUIDs are unguessable bearer-style IDs; no personal data stored, so no login is acceptable.
- Validate all query/path params server-side (slug pattern `^[a-z0-9-]+$`, enums for slot/set/primary).
- Never pass raw query params into a Mongo filter (prevents operator injection like `?set[$ne]=x`); build
  filters only from validated values.
- Frontend renders text with Vue interpolation (auto-escaped); no `v-html` on scraped data.

**Hardening pass (2026-12, `backend/security.py`):**
- **Rate limits (availability):** in-memory sliding window, keyed by client IP (first `X-Forwarded-For`
  entry). Profile creation 10/hour per client **and 200/hour app-wide** (the global cap can't be bypassed by
  forging headers and is what protects the 512 MB cluster); other writes 120/min, reads 600/min per client;
  `/api/health` and CORS preflights are exempt. Over-limit requests get `429` + `Retry-After`. The limiter
  sits inside CORS so the browser can read the 429. Memory is bounded (10k keys, LRU eviction).
- **API headers:** `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`,
  HSTS, a deny-all CSP on `/api/*` JSON, and `Cache-Control: no-store` on profile responses.
- **Site CSP** (`<meta>`, production builds only, from `vite.config.js`): scripts/fonts/images only from the
  site itself, network calls only to the API origin from `VITE_API_URL`; inline styles allowed for Vuetify's
  theme, inline scripts blocked.
- **Supply chain:** hash-pinned Python locks (`pip-compile --generate-hashes`), dev/test tools not installed
  in production, `npm ci` from the lockfile, GitHub Actions pinned to commit SHAs, Dependabot weekly PRs.

Residual risks (accepted): `X-Forwarded-For` can be forged, so per-client limits are best-effort (the global
cap still holds); limits reset when Render restarts the process and wouldn't be shared across multiple
instances; a profile code works like a password, so anyone who has one can edit that checklist; Atlas allows
`0.0.0.0/0`, so the connection-string credentials are the boundary; Swagger UI at `/docs` loads its scripts
from a CDN, so `/docs` has no CSP.

## 9. Stretch goals (only after the core is deployed and rubric-checked)

1. **My Teams:** user saves named squads (lists of slugs) in their profile; view shows unmodded/outdated members
   with their recommended mods — answers "who should I mod next" without AI.
2. **AI advisor:** built as the rule-based advisor above instead (decided 2026-12-14: free, instant, testable).
   An LLM layer could later explain its results, but only from the backend with a key in Render env and spend caps.
