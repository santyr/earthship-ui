import { CONTROL_CATALOG } from '../../lib/controls/catalog.js'
export const CONTROL_RESULT_ITEMS = [...new Set(Object.values(CONTROL_CATALOG).map(c => c.resultItem).filter(Boolean))]
// One fixed acquisition loop across all pending requests, independent of routes
// and clients. A result is only interpreted by the canonical request protocol.
export function createControlResultFeed({ reader, events = null, now = Date.now, schedule = setTimeout, cancel = clearTimeout } = {}) {
  if (!reader?.read) throw Error('Result reader required')
  const listeners = new Set(), versions = new Map()
  let stopEvents = null
  let snapshot = Object.freeze({}), key = '{}', timer = null, pending = null, closed = false, epoch = 0
  function idle() { stopEvents?.(); stopEvents = null; cancel(timer); timer = null; snapshot = Object.freeze({}); key = '{}'; epoch++ }
  function publish(next) {
    const serialized = JSON.stringify(next)
    if (serialized === key) return
    key = serialized; snapshot = Object.freeze(next)
    for (const listener of [...listeners]) try { listener(snapshot) } catch { listeners.delete(listener) }
    if (!listeners.size) idle()
  }
  function refresh() {
    if (closed || !listeners.size) return Promise.resolve()
    if (pending) return pending
    cancel(timer); timer = null
    const generation = epoch
    pending = Promise.resolve().then(async () => {
      const next = {}, acquiredVersions = new Map(versions)
      for (let i = 0; i < CONTROL_RESULT_ITEMS.length; i += 2) {
        const names = CONTROL_RESULT_ITEMS.slice(i, i + 2)
        const results = await Promise.allSettled(names.map(name => reader.read(name)))
        if (closed || generation !== epoch || !listeners.size) return
        for (let j = 0; j < names.length; j++) {
          const row = results[j].status === 'fulfilled' ? results[j].value : null
          if (row && Number.isFinite(row.acquiredAt) && row.acquiredAt <= now() && row.acquiredAt + 5000 > now()
            && typeof row.state === 'string' && Buffer.byteLength(row.state) <= 8192) next[names[j]] = row.state
        }
      }
      if (!closed && generation === epoch && listeners.size) publish(Object.fromEntries(CONTROL_RESULT_ITEMS.flatMap(name => versions.get(name) !== acquiredVersions.get(name) ? (snapshot[name] === undefined ? [] : [[name, snapshot[name]]]) : (next[name] === undefined ? [] : [[name, next[name]]]))))
    }).finally(() => {
      pending = null
      if (!closed && listeners.size) { timer = schedule(() => { timer = null; void refresh() }, 1000); timer?.unref?.() }
    })
    return pending
  }
  return {
    subscribe(listener) {
      if (closed || typeof listener !== 'function' || listeners.size >= 8) throw Error('Result subscription unavailable')
      listeners.add(listener)
      try { if (events && !stopEvents) stopEvents = events.subscribe(event => {
        if (event.type === 'state' && CONTROL_RESULT_ITEMS.includes(event.name) && typeof event.state === 'string' && Buffer.byteLength(event.state) <= 8192) { versions.set(event.name, (versions.get(event.name) ?? 0) + 1); publish({ ...snapshot, [event.name]: event.state }) }
        else if (event.type === 'connected') void refresh()
      })
      listener(snapshot) } catch (error) { listeners.delete(listener); if (!listeners.size) idle(); throw error }
      void refresh()
      let stopped = false
      return () => { if (stopped) return; stopped = true; listeners.delete(listener); if (!listeners.size) idle() }
    },
    refresh,
    isReady() { return events?.statistics.connected === true },
    ready() { return events ? events.ready() : Promise.reject(Error('Ordered result stream required before command submission')) },
    close() { if (closed) return; closed = true; listeners.clear(); idle() },
    get statistics() { return { subscribers: listeners.size, pending: !!pending, cachedItems: Object.keys(snapshot).length, closed } },
  }
}
