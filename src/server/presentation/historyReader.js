import { createClient } from '../../lib/openhab/client.js'

// A stopped/restarting OpenHAB must not impose the healthy five-minute history
// cadence after it returns. Retry only temporary acquisition failures; malformed
// or oversized source data retains its existing cadence and refusal behavior.
export function historyRetryDelay(error) {
  const temporary = /^History (acquisition|cache) capacity unavailable$/.test(error?.message ?? '')
    || /^getHistory [A-Za-z_][A-Za-z0-9_]* (?:401|403|404|408|429|5\d\d)$/.test(error?.message ?? '')
    || error?.name === 'TimeoutError'
    || error?.name === 'TypeError' && error.message === 'fetch failed'
  return temporary ? 15000 : 300000
}

// Reuse the existing bounded response parser and boundary semantics. This is a
// process-wide acquisition owner; raw histories stay behind server projections.
export function createHistoryReader({ upstream, authorization, items, fetchImpl = fetch, now = Date.now,
  maxEntries = 4, maxConcurrent = 2, cacheMs = 300000, maxWindowMs = 7 * 86400000, recovery } = {}) {
  const origin = new URL(upstream)
  if (!['http:', 'https:'].includes(origin.protocol) || origin.username || origin.password || origin.pathname !== '/' || origin.search || origin.hash) throw Error('History origin required')
  if (!Array.isArray(items) || items.length > 64 || new Set(items).size !== items.length || items.some(name => !/^[A-Za-z_][A-Za-z0-9_]{0,127}$/.test(name))) throw Error('Registered history Items required')
  // General charts support 30 days. Callers must opt into that window;
  // station/day readers retain their smaller configured acquisition limits.
  // Response bytes, rows, concurrency and cache entries remain independently bounded.
  for (const [value, low, high] of [[maxEntries, 1, 8], [maxConcurrent, 1, 2], [cacheMs, 0, 300000], [maxWindowMs, 1, 30 * 86400000]]) if (!Number.isInteger(value) || value < low || value > high) throw Error('Invalid history bound')
  const allowed = new Set(items), entries = new Map()
  let active = 0, closed = false
  const client = createClient({ openhabUrl: origin.origin, readTimeoutMs: 10000,
    fetchImpl: (url, options) => fetchImpl(url, { ...options, redirect: 'error', headers: { ...options.headers, ...(authorization ? { Authorization: authorization } : {}) } }),
  })
  function read(name, { starttime, endtime, includeStartState = false } = {}) {
    if (closed) return Promise.reject(Error('History owner closed'))
    const qualified = value => typeof value === 'string' && /^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(value)
    const start = qualified(starttime) ? Date.parse(starttime) : NaN, end = qualified(endtime) ? Date.parse(endtime) : NaN
    if (!allowed.has(name) || !Number.isFinite(start) || !Number.isFinite(end) || end < start || end - start > maxWindowMs || end > now() || typeof includeStartState !== 'boolean') return Promise.reject(Error('Invalid registered history window'))
    const key = JSON.stringify([name, start, end, includeStartState])
    let entry = entries.get(key)
    if (entry?.pending) return entry.pending
    if (entry?.value && entry.expires > now()) return Promise.resolve(entry.value)
    if (entry) entries.delete(key)
    if (active >= maxConcurrent) return Promise.reject(Error('History acquisition capacity unavailable'))
    // Evict only settled entries. Pending work is never displaced by a client.
    for (const [candidate, held] of entries) {
      if (entries.size < maxEntries) break
      if (!held.pending) entries.delete(candidate)
    }
    if (entries.size >= maxEntries) return Promise.reject(Error('History cache capacity unavailable'))
    entry = { controller: new AbortController(), pending: null, value: null, expires: 0 }
    entries.set(key, entry); active++
    entry.pending = Promise.resolve().then(async () => {
      try {
        const window = { starttime: new Date(start).toISOString(), endtime: new Date(end).toISOString(), includeStartState }
        const original = await client.getHistory(name, { ...window, signal: entry.controller.signal })
        if (closed || entry.controller.signal.aborted) throw Error('History acquisition cancelled')
        const acquiredAt = now()
        const { rows, reconstruction } = recovery ? await recovery.supplement(name, window, original) : { rows: original }
        if (closed || entry.controller.signal.aborted) throw Error('History acquisition cancelled')
        const value = Object.freeze({ name, ...window, acquiredAt, rows: Object.freeze(rows.map(Object.freeze)),
          ...(reconstruction ? { reconstruction: Object.freeze(reconstruction) } : {}) })
        entry.value = value; entry.expires = acquiredAt + cacheMs
        return value
      } catch (error) { entries.delete(key); throw error }
      finally { entry.pending = null; active-- }
    })
    return entry.pending
  }
  return { read, close() { closed = true; for (const entry of entries.values()) { entry.controller.abort(); entry.value = null } entries.clear() },
    get statistics() { return { entries: entries.size, active, cached: [...entries.values()].filter(entry => entry.value).length, closed } } }
}
