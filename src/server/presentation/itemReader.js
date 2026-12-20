import { CONTROL_CATALOG } from '../../lib/controls/catalog.js'
const ALLOWED_THINGS = new Set(['astro:sun:local', 'astro:moon:local', ...Object.values(CONTROL_CATALOG).map(c => c.providerThingUid).filter(Boolean)])
// One bounded acquisition owner per process. Acquisition time is transport
// evidence only; producers must preserve original clocks embedded in Item state.
export function createOpenhabItemReader({ upstream, authorization, items, things = [], maxItems = 64, trustedThings = [], fetchImpl = fetch, now = Date.now, cacheMs = 1000, timeoutMs = 10000, maxBytes = 65536, maxConcurrent = 4 }) {
  const origin = new URL(upstream)
  if (!['http:', 'https:'].includes(origin.protocol) || origin.username || origin.password || origin.pathname !== '/' || origin.search || origin.hash) throw Error('OpenHAB origin required')
  if (!Number.isInteger(maxItems) || maxItems < 1 || maxItems > 256 || !Array.isArray(trustedThings) || trustedThings.length > 26
    || trustedThings.some(uid => typeof uid !== 'string' || !/^[A-Za-z0-9_.:-]{1,256}$/.test(uid))) throw Error('Invalid explicit source registry')
  const allowedThings = new Set([...ALLOWED_THINGS, ...trustedThings])
  if (!Array.isArray(items) || items.length > maxItems || new Set(items).size !== items.length || items.some(name => !/^[A-Za-z_][A-Za-z0-9_]{0,127}$/.test(name))) throw Error('Invalid registered Items')
  for (const [value, min, max] of [[cacheMs, 0, 5000], [timeoutMs, 1, 10000], [maxBytes, 1, 262144], [maxConcurrent, 1, 8]]) if (!Number.isInteger(value) || value < min || value > max) throw Error('Invalid Item acquisition bound')
  if (!Array.isArray(things) || things.length > allowedThings.size || new Set(things).size !== things.length || things.some(uid => !allowedThings.has(uid))) throw Error('Invalid registered Things')
  const entries = new Map([...items, ...things.map(uid => 'thing:' + uid)].map(name => [name, { value: null, expires: 0, pending: null, controller: null }]))
  let active = 0, closed = false
  // A full startup batch can otherwise suppress analytics until its next poll.
  // Neither waiter reserves an active slot. Alarms always get first refusal.
  const waiting = { alarm: null, analytics: null }
  function enqueue(name, entry, slot) {
    return new Promise((resolve, reject) => {
      const start = performance.now()
      const timer = setTimeout(() => waiting[slot]?.cancel(), Math.min(1000, timeoutMs))
      waiting[slot] = {
        cancel() {
          clearTimeout(timer); waiting[slot] = null; entry.pending = null
          reject(Error('Item acquisition capacity unavailable'))
        },
        run() {
          const elapsed = Math.ceil(performance.now() - start)
          if (elapsed >= Math.min(1000, timeoutMs)) return this.cancel()
          clearTimeout(timer); waiting[slot] = null
          resolve(acquire(name, entry, timeoutMs - elapsed))
        },
      }
    })
  }
  async function acquire(name, entry, budget = timeoutMs) {
    active++
    const controller = new AbortController(); entry.controller = controller
    const timeout = setTimeout(() => controller.abort(), budget); timeout.unref?.()
    let reader
    try {
      const response = await fetchImpl(new URL(name.startsWith('thing:') ? '/rest/things/' + encodeURIComponent(name.slice(6)) : '/rest/items/' + encodeURIComponent(name), origin), {
        headers: { Accept: 'application/json', ...(authorization ? { Authorization: authorization } : {}) }, signal: controller.signal, redirect: 'error',
      })
      if (response.status === 404 && !name.startsWith('thing:')) throw Object.assign(Error('OpenHAB Item not found'), { code: 'openhab-item-not-found', acquiredAt: now() })
      if (!response.ok || !response.body) throw Error('OpenHAB Item unavailable')
      const length = Number(response.headers.get('content-length'))
      if (Number.isFinite(length) && length > maxBytes) throw Error('OpenHAB Item response exceeds bound')
      reader = response.body.getReader()
      const chunks = []; let bytes = 0
      while (true) {
        const { value, done } = await reader.read(); if (done) break
        bytes += value.byteLength
        if (bytes > maxBytes) throw Error('OpenHAB Item response exceeds bound')
        chunks.push(value)
      }
      if (closed || controller.signal.aborted) throw Error('OpenHAB Item acquisition cancelled')
      const dto = JSON.parse(Buffer.concat(chunks, bytes).toString('utf8'))
      let result
      if (name.startsWith('thing:')) {
        if (dto.UID !== name.slice(6) || typeof dto.statusInfo?.status !== 'string' || dto.statusInfo.status.length > 64) throw Error('Invalid Thing status response')
        const details = {}
        for (const key of ['statusDetail', 'description']) if (typeof dto.statusInfo[key] === 'string') {
          if (Buffer.byteLength(dto.statusInfo[key]) > 512) throw Error('Thing status detail exceeds bound')
          details[key] = dto.statusInfo[key]
        }
        result = Object.freeze({ uid: dto.UID, status: dto.statusInfo.status, ...details, acquiredAt: now() })
      } else {
        if (dto.name !== name || typeof dto.state !== 'string') throw Error('Invalid OpenHAB Item response')
        result = Object.freeze({ name, state: dto.state, ...(typeof dto.lastStateUpdate === 'string' && dto.lastStateUpdate.length <= 128 || typeof dto.lastStateUpdate === 'number' && Number.isFinite(dto.lastStateUpdate) ? { lastStateUpdate: dto.lastStateUpdate } : {}), acquiredAt: now() })
      }
      entry.value = result; entry.expires = now() + cacheMs
      return result
    } catch (error) { entry.value = null; entry.expires = 0; throw error }
    finally {
      controller.abort(); await reader?.cancel().catch(() => {}); reader?.releaseLock()
      clearTimeout(timeout); entry.controller = null; entry.pending = null; active--
      waiting.alarm?.run()
      if (active < maxConcurrent) waiting.analytics?.run()
    }
  }
  return {
    read(name, { waitForCapacity = false } = {}) {
      if (closed) return Promise.reject(Error('Item acquisition owner closed'))
      const entry = entries.get(name)
      if (!entry) return Promise.reject(Error('Unregistered Item'))
      if (entry.pending) return entry.pending
      if (entry.value && now() < entry.expires) return Promise.resolve(entry.value)
      entry.value = null
      const slot = name === 'Energy_Analytics_JSON' ? 'analytics' : 'alarm'
      if (active >= maxConcurrent && waitForCapacity && !waiting[slot]) return entry.pending = enqueue(name, entry, slot)
      if (active >= maxConcurrent) return Promise.reject(Error('Item acquisition capacity unavailable'))
      return entry.pending = acquire(name, entry)
    },
    close() { closed = true; waiting.alarm?.cancel(); waiting.analytics?.cancel(); for (const entry of entries.values()) { entry.controller?.abort(); entry.value = null; entry.expires = 0 } },
    get statistics() { return { registered: entries.size, active, cached: [...entries.values()].filter(entry => entry.value !== null).length, closed } },
  }
}
