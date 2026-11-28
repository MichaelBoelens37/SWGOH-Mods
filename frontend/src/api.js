import axios from 'axios'

// One configured axios instance; every request in the app goes through the functions below,
// so switching between the local and deployed API is only a change to VITE_API_URL.
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:8000',
  timeout: 90_000, // Render's free tier can take ~1 min to wake from sleep
})

const enc = encodeURIComponent

export const getHealth = () => api.get('/api/health').then((r) => r.data)
export const getMeta = () => api.get('/api/meta').then((r) => r.data)
export const getCharacters = (params = {}) => api.get('/api/characters', { params }).then((r) => r.data)
export const createProfile = () => api.post('/api/profiles').then((r) => r.data.id)
/** Always a 200 response (true/false), so checking an unknown code never logs a red 404. */
export const profileExists = (profileId) => api.get(`/api/profiles/${enc(profileId)}/exists`).then((r) => r.data.exists)
export const getMods = (profileId) => api.get(`/api/profiles/${enc(profileId)}/mods`).then((r) => r.data)
export const markModded = (profileId, slug) =>
  api.put(`/api/profiles/${enc(profileId)}/modded/${enc(slug)}`).then((r) => r.data)
export const unmarkModded = (profileId, slug) => api.delete(`/api/profiles/${enc(profileId)}/modded/${enc(slug)}`)

const squadsUrl = (profileId, squadId) => `/api/profiles/${enc(profileId)}/squads${squadId ? `/${enc(squadId)}` : ''}`
export const getSquads = (profileId) => api.get(squadsUrl(profileId)).then((r) => r.data)
export const createSquad = (profileId, squad) => api.post(squadsUrl(profileId), squad).then((r) => r.data)
export const updateSquad = (profileId, id, squad) => api.put(squadsUrl(profileId, id), squad).then((r) => r.data)
export const deleteSquad = (profileId, id) => api.delete(squadsUrl(profileId, id))
export const reorderSquads = (profileId, ids) => api.put(squadsUrl(profileId, 'order'), { ids }).then((r) => r.data)

/** Ask the mod advisor. Can take a few seconds (one Claude call on the server). */
export const askAdvisor = (profileId, mod) =>
  api.post(`/api/profiles/${enc(profileId)}/advisor`, mod).then((r) => r.data)

/** HTTP status of a failed request, or null for network errors/timeouts. */
export const statusOf = (err) => err?.response?.status ?? null

/** Human-readable reason for a failed request (never a stack trace). */
export function errorMessage(err) {
  if (err?.code === 'ECONNABORTED') return 'The server took too long to respond.'
  if (!err?.response) return "Can't reach the server. Check your connection."
  const detail = err.response.data?.detail
  return typeof detail === 'string' ? detail : `Request failed (${err.response.status}).`
}
