import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { readObservation } from '../../lib/household/observationServer.js'
import { parseHouseholdState, HOUSEHOLD_STATE_MAX_BYTES } from '../../lib/household/state.js'

// Retain only one validated immutable state and one in-flight read. Domain
// consumers still evaluate original product deadlines at their own projection
// clock; the short acquisition cache cannot extend any source validity.
export function createSharedStateReader({ path = resolve(homedir(), '.local/state/household-intel/shared-state/current.json'), now = Date.now, read = readObservation, validate = parseHouseholdState, cacheMs = 1000 } = {}) {
  if (!Number.isInteger(cacheMs) || cacheMs < 0 || cacheMs > 5000) throw Error('Invalid shared-state cache bound')
  let cached = null, expires = 0, pending = null, closed = false
  async function acquire() {
    try {
      const at = now(); let state = null
      await read(path, at, async (raw, options) => { state = await validate(raw, options); return state }, HOUSEHOLD_STATE_MAX_BYTES)
      if (closed || !state) throw Error('Shared state unavailable')
      cached = state; expires = at + cacheMs
      return state
    } catch (error) { cached = null; expires = 0; throw error }
    finally { pending = null }
  }
  return {
    read() {
      if (closed) return Promise.reject(Error('Shared-state owner closed'))
      if (pending) return pending
      if (cached && now() < expires) return Promise.resolve(cached)
      cached = null
      // Defer invocation so a synchronous injected read failure cannot leave a
      // rejected promise installed after acquire's finally cleared it.
      pending = Promise.resolve().then(acquire)
      return pending
    },
    close() { closed = true; cached = null; expires = 0 },
    get statistics() { return { cached: cached !== null, pending: pending !== null, closed } },
  }
}
