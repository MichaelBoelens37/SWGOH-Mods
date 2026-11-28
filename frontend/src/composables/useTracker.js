/**
 * All app state + actions in one place (no Pinia needed at this size).
 *
 * App.vue calls useTracker() and passes pieces down as props; children emit events back up.
 * The state lives at module level, so every caller shares the same refs.
 *
 * Server is the source of truth for "modded vs outdated": we only remember the profile id
 * (localStorage) and render what GET /mods returns, updating optimistically on clicks.
 */
import { computed, reactive, ref, watch } from 'vue'
import * as api from '../api'
import { VALID_PRIMARIES } from '../constants'

const STORAGE_KEY = 'swgoh-mod-tracker.profileId'

// ---- state ----------------------------------------------------------------------------------
const phase = ref('waking') // waking -> loading -> ready | error
const fatalError = ref('')
const allCharacters = ref([]) // every active character (for stats + filter options)
const serverRows = ref([]) // result of the current server-side filters
const rowsLoading = ref(false)
const meta = ref(null)
const profileId = ref(null)
const modded = ref(new Set()) // slugs modded against the CURRENT build
const outdated = ref([]) // Outdated objects from the API (build changed since modding)
const pending = ref(new Set()) // slugs with a save in flight
const notice = ref(null) // { text, type: 'error' | 'success', retry?: fn }
const squads = ref([]) // [{ id, name, members: [slug] }] saved in the profile

const filters = reactive({ search: '', status: 'all', set: null, slot: null, primary: null, faction: null, tag: null })

// ---- helpers --------------------------------------------------------------------------------
function readStoredId() {
  try { return localStorage.getItem(STORAGE_KEY) } catch { return null } // private mode etc.
}
function storeId(id) {
  try { localStorage.setItem(STORAGE_KEY, id) } catch { /* still works for this session */ }
}
function applyMods(data) {
  modded.value = new Set(data.modded)
  outdated.value = data.outdated
}
function notify(text, type = 'error', retry = null) {
  notice.value = { text, type, retry, id: Date.now() }
}

// ---- derived --------------------------------------------------------------------------------
const outdatedSlugs = computed(() => new Set(outdated.value.map((o) => o.slug)))

function statusOf(slug) {
  if (modded.value.has(slug)) return 'checked'
  if (outdatedSlugs.value.has(slug)) return 'outdated'
  return 'unchecked'
}

const serverFilterActive = computed(() => !!(filters.set || (filters.slot && filters.primary) || filters.faction || filters.tag))

/** Rows after server filters (set/slot/primary/faction/tag) + client filters (name, status). */
const rows = computed(() => {
  const base = serverFilterActive.value ? serverRows.value : allCharacters.value
  const q = filters.search.trim().toLowerCase()
  return base.filter((c) => {
    if (q && !c.name.toLowerCase().includes(q)) return false
    if (filters.status === 'modded') return statusOf(c.slug) !== 'unchecked'
    if (filters.status === 'unmodded') return statusOf(c.slug) === 'unchecked'
    return true
  })
})

const stats = computed(() => {
  const withBuild = allCharacters.value.filter((c) => c.hasBuild).length
  const marked = modded.value.size + outdated.value.length
  return {
    total: allCharacters.value.length,
    withBuild,
    marked,
    pct: withBuild ? Math.round((marked / withBuild) * 100) : 0,
    outdated: outdated.value.length,
  }
})

const factionOptions = computed(() => [...new Set(allCharacters.value.flatMap((c) => c.factions))].sort())
const tagOptions = computed(() => [...new Set(allCharacters.value.flatMap((c) => c.tags))].sort())
const primaryOptions = computed(() => (filters.slot ? VALID_PRIMARIES[filters.slot] : []))
const activeFilterCount = computed(
  () => [filters.set, filters.slot && filters.primary, filters.faction, filters.tag, filters.status !== 'all'].filter(Boolean).length,
)

// ---- server-side filtering ------------------------------------------------------------------
let requestSeq = 0 // ignore responses that arrive after a newer request was sent

/** Query params for the API. A slot without a primary filters nothing, so it isn't sent. */
const serverParams = computed(() => {
  const params = {}
  if (filters.set) params.set = filters.set
  if (filters.slot && filters.primary) Object.assign(params, { slot: filters.slot, primary: filters.primary })
  if (filters.faction) params.faction = filters.faction
  if (filters.tag) params.tag = filters.tag
  return params
})

async function fetchFiltered() {
  if (!serverFilterActive.value) return
  const seq = ++requestSeq
  rowsLoading.value = true
  try {
    const data = await api.getCharacters(serverParams.value)
    if (seq === requestSeq) serverRows.value = data
  } catch (err) {
    if (seq === requestSeq) notify(`Search failed: ${api.errorMessage(err)}`, 'error', fetchFiltered)
  } finally {
    if (seq === requestSeq) rowsLoading.value = false
  }
}

watch(() => filters.slot, (slot) => {
  if (filters.primary && !(slot && VALID_PRIMARIES[slot].includes(filters.primary))) filters.primary = null
})
// Compare as a string so picking a slot (no primary yet) doesn't re-send the same query.
watch(() => JSON.stringify(serverParams.value), () => {
  fetchFiltered() // errors handled inside; never rejects
})

function clearFilters() {
  Object.assign(filters, { search: '', status: 'all', set: null, slot: null, primary: null, faction: null, tag: null })
}

// ---- startup --------------------------------------------------------------------------------
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

async function loadProfile() {
  let id = readStoredId()
  // Ask "does it exist?" first (always 200) instead of letting GET /mods answer 404,
  // because every 4xx response shows up as a red error in the browser console.
  if (id && UUID_RE.test(id) && (await api.profileExists(id))) {
    const [mods, sq] = await Promise.all([api.getMods(id), api.getSquads(id)])
    applyMods(mods)
    squads.value = sq
    profileId.value = id
    return
  }
  id = await api.createProfile() // first visit, or stored id unknown to the server
  storeId(id)
  profileId.value = id
  applyMods({ modded: [], outdated: [] })
  squads.value = []
}

async function start() {
  phase.value = 'waking'
  fatalError.value = ''
  try {
    await api.getHealth() // wakes Render if it was asleep
    phase.value = 'loading'
    const [chars, m] = await Promise.all([api.getCharacters(), api.getMeta(), loadProfile()])
    allCharacters.value = chars
    meta.value = m
    phase.value = 'ready'
    fetchFiltered()
  } catch (err) {
    fatalError.value = api.errorMessage(err)
    phase.value = 'error'
  }
}

// ---- actions --------------------------------------------------------------------------------
/** Optimistic toggle: update the UI now, roll back + show an error if the server says no. */
async function setModded(slug, name, wantModded) {
  if (!profileId.value || pending.value.has(slug)) return
  const before = { modded: new Set(modded.value), outdated: [...outdated.value] }
  const nextModded = new Set(modded.value)
  if (wantModded) nextModded.add(slug)
  else nextModded.delete(slug)
  modded.value = nextModded
  outdated.value = outdated.value.filter((o) => o.slug !== slug)
  pending.value = new Set(pending.value).add(slug)
  try {
    if (wantModded) await api.markModded(profileId.value, slug)
    else await api.unmarkModded(profileId.value, slug)
  } catch (err) {
    modded.value = before.modded
    outdated.value = before.outdated
    notify(`Couldn't save ${name}. ${api.errorMessage(err)}`, 'error', () => setModded(slug, name, wantModded))
  } finally {
    const p = new Set(pending.value)
    p.delete(slug)
    pending.value = p
  }
}

/** Switch to a profile code from another device. Returns true on success. */
async function loadProfileCode(code) {
  const id = code.trim().toLowerCase()
  try {
    if (!UUID_RE.test(id) || !(await api.profileExists(id))) {
      notify("That code doesn't match any checklist.")
      return false
    }
    const [mods, sq] = await Promise.all([api.getMods(id), api.getSquads(id)])
    applyMods(mods)
    squads.value = sq
    profileId.value = id
    storeId(id)
    notify('Checklist loaded from that code.', 'success')
    return true
  } catch (err) {
    notify(api.errorMessage(err))
    return false
  }
}

async function copyProfileCode() {
  try {
    await navigator.clipboard.writeText(profileId.value)
    notify('Profile code copied. Use it on another device to load this checklist.', 'success')
  } catch {
    notify("Couldn't copy automatically. Select the code and copy it manually.")
  }
}

// ---- squads ---------------------------------------------------------------------------------
const characterBySlug = computed(() => new Map(allCharacters.value.map((c) => [c.slug, c])))

/** Create (no id) or update (with id) a squad. Returns true on success; errors show a message. */
async function saveSquad({ id, name, members }) {
  try {
    if (id) {
      const saved = await api.updateSquad(profileId.value, id, { name, members })
      squads.value = squads.value.map((s) => (s.id === id ? saved : s))
    } else {
      squads.value = [...squads.value, await api.createSquad(profileId.value, { name, members })]
    }
    notify(`Saved squad "${name}".`, 'success')
    return true
  } catch (err) {
    notify(`Couldn't save the squad. ${api.errorMessage(err)}`)
    return false
  }
}

/** Optimistic delete with rollback, like the modded checkboxes. */
async function removeSquad(squad) {
  const before = squads.value
  squads.value = squads.value.filter((s) => s.id !== squad.id)
  try {
    await api.deleteSquad(profileId.value, squad.id)
  } catch (err) {
    squads.value = before
    notify(`Couldn't delete "${squad.name}". ${api.errorMessage(err)}`, 'error', () => removeSquad(squad))
  }
}

/** Move a squad up (-1) or down (+1) in priority. Optimistic, rolls back on failure. */
async function moveSquad(squad, delta) {
  const before = squads.value
  const i = before.findIndex((s) => s.id === squad.id)
  const j = i + delta
  if (i < 0 || j < 0 || j >= before.length) return
  const next = [...before]
  ;[next[i], next[j]] = [next[j], next[i]]
  squads.value = next
  try {
    await api.reorderSquads(profileId.value, next.map((s) => s.id))
  } catch (err) {
    squads.value = before
    notify(`Couldn't change the order. ${api.errorMessage(err)}`, 'error', () => moveSquad(squad, delta))
  }
}

export function useTracker() {
  return {
    phase, fatalError, allCharacters, rows, rowsLoading, meta, profileId, outdated, pending, notice, filters,
    stats, factionOptions, tagOptions, primaryOptions, activeFilterCount,
    statusOf, start, setModded, clearFilters, loadProfileCode, copyProfileCode, notify,
    squads, characterBySlug, saveSquad, removeSquad, moveSquad,
  }
}
