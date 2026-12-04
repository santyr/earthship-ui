import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { readWeatherSupplement } from '../../lib/household/observationServer.js'
const filenames = { capabilities: 'weather-capabilities.json', production: 'production-forecast.json', rain: 'rain-candidates.json', marginal: 'marginal-candidates.json' }

// Four fixed bounded reports, one in-flight batch and one short cache per
// process. Failures replace individual entries with null; old success is never
// silently retained. Validators/receipts remain owned by observationServer.
export function createWeatherSupplementReader({ directory = resolve(homedir(), '.local/state/earthship-weather/shadow/google-local-v2'), now = Date.now, read = readWeatherSupplement, cacheMs = 1000 } = {}) {
  if (!Number.isInteger(cacheMs) || cacheMs < 0 || cacheMs > 5000) throw Error('Invalid supplement cache bound')
  let cached = null, expires = 0, pending = null, closed = false
  return {
    read() {
      if (closed) return Promise.reject(Error('Supplement reader closed'))
      if (pending) return pending
      if (cached && now() < expires) return Promise.resolve(cached)
      cached = null
      pending = Promise.resolve().then(async () => {
        try {
          const at = now(), entries = Object.entries(filenames)
          const results = await Promise.allSettled(entries.map(([kind, file]) => read({ kind, path: resolve(directory, file), nowMs: at })))
          if (closed) throw Error('Supplement reader closed')
          cached = Object.freeze(Object.fromEntries(entries.map(([kind], index) => [kind, results[index].status === 'fulfilled' ? results[index].value : null])))
          expires = at + cacheMs
          return cached
        } finally { pending = null }
      })
      return pending
    },
    close() { closed = true; cached = null; expires = 0 },
    get statistics() { return { cached: cached !== null, pending: pending !== null, closed } },
  }
}
