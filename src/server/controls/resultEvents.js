import { CONTROL_RESULT_ITEMS } from './resultFeed.js'
// One bounded same-origin upstream result stream. Private authorization stays
// here; no browser receives raw result Items or this transport's credentials.
export function createControlResultEvents(options = {}) {
  return createOpenhabStateEvents({ ...options, items: CONTROL_RESULT_ITEMS })
}
export function createOpenhabStateEvents({ upstream, authorization, items, fetchImpl = fetch, schedule = setTimeout, cancel = clearTimeout } = {}) {
  if (!Array.isArray(items) || !items.length || items.length > 32 || new Set(items).size !== items.length || items.some(name => typeof name !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]{0,127}$/.test(name))) throw Error('Fixed Item registry required')
  const allowed = new Set(items)
  const origin = new URL(upstream)
  if (!['http:', 'https:'].includes(origin.protocol) || origin.username || origin.password || origin.pathname !== '/' || origin.search || origin.hash) throw Error('OpenHAB origin required')
  const url = new URL('/rest/events', origin)
  url.searchParams.set('topics', items.map(name => `openhab/items/${name}/statechanged`).join(','))
  const listeners = new Set(), waiters = new Set()
  let closed = false, connected = false, controller = null, pending = null, reconnect = null, idleTimer = null, delay = 1000
  function emit(event) { for (const listener of [...listeners]) try { listener(event) } catch { listeners.delete(listener) } }
  function settle(error) {
    for (const waiter of waiters) { cancel(waiter.timer); error ? waiter.reject(error) : waiter.resolve() }
    waiters.clear()
  }
  function stop() {
    cancel(reconnect); reconnect = null; cancel(idleTimer); idleTimer = null
    controller?.abort(); connected = false; settle(Error('Result stream unavailable'))
  }
  function connect() {
    if (closed || !listeners.size || pending) return
    controller = new AbortController()
    const active = controller
    const watchdog = () => { cancel(idleTimer); idleTimer = schedule(() => active.abort(), 60000); idleTimer?.unref?.() }
    pending = Promise.resolve().then(async () => {
      let reader
      const opening = schedule(() => active.abort(), 10000); opening?.unref?.()
      try {
        const response = await fetchImpl(url, { signal: active.signal, redirect: 'error', headers: { Accept: 'text/event-stream', ...(authorization ? { Authorization: authorization } : {}) } })
        cancel(opening)
        if (!response.ok || !response.headers.get('content-type')?.includes('text/event-stream') || !response.body || closed || active.signal.aborted) throw Error('Result stream unavailable')
        reader = response.body.getReader(); connected = true; delay = 1000; watchdog(); settle(); emit({ type: 'connected' })
        const decoder = new TextDecoder(); let buffer = '', data = ''
        const line = value => {
          if (value === '') {
            if (data) {
              try {
                const message = JSON.parse(data), match = /^openhab\/items\/([^/]+)\/statechanged$/.exec(message.topic)
                const payload = typeof message.payload === 'string' ? JSON.parse(message.payload) : null
                if (match && allowed.has(match[1]) && typeof payload?.value === 'string' && Buffer.byteLength(payload.value) <= 8192) emit({ type: 'state', name: match[1], state: payload.value })
              } catch { /* Malformed frames never become equipment outcomes. */ }
            }
            data = ''
          } else if (value.startsWith('data:')) {
            data += (data ? '\n' : '') + value.slice(5).replace(/^ /, '')
            if (Buffer.byteLength(data) > 65536) throw Error('Result event exceeds bound')
          }
        }
        while (!closed && listeners.size && !active.signal.aborted) {
          const { value, done } = await reader.read(); if (done) break
          if (value.byteLength > 65536) throw Error('Result event chunk exceeds bound')
          watchdog(); buffer += decoder.decode(value, { stream: true })
          let at
          while ((at = buffer.indexOf('\n')) !== -1) { const next = buffer.slice(0, at).replace(/\r$/, ''); buffer = buffer.slice(at + 1); line(next) }
          if (Buffer.byteLength(buffer) > 65536) throw Error('Result event line exceeds bound')
        }
      } catch { /* Reconnect without replaying a command. */ }
      finally {
        cancel(opening); cancel(idleTimer); idleTimer = null; connected = false
        active.abort(); void reader?.cancel().catch(() => {}); reader?.releaseLock()
        emit({ type: 'disconnected' })
      }
    }).finally(() => {
      pending = null; controller = null
      if (!closed && listeners.size) { reconnect = schedule(() => { reconnect = null; connect() }, delay); reconnect?.unref?.(); delay = Math.min(30000, delay * 2) }
    })
  }
  return {
    subscribe(listener) {
      if (closed || typeof listener !== 'function' || listeners.size >= 8) throw Error('Result stream subscription unavailable')
      listeners.add(listener); connect()
      let stopped = false
      return () => { if (stopped) return; stopped = true; listeners.delete(listener); if (!listeners.size) stop() }
    },
    ready() {
      if (closed || !listeners.size) return Promise.reject(Error('Result stream unavailable'))
      if (connected) return Promise.resolve()
      if (waiters.size >= 8) return Promise.reject(Error('Result readiness capacity unavailable'))
      return new Promise((resolve, reject) => {
        const waiter = { resolve, reject, timer: null }
        waiter.timer = schedule(() => { waiters.delete(waiter); reject(Error('Result stream unavailable')) }, 10000); waiter.timer?.unref?.()
        waiters.add(waiter)
      })
    },
    close() { if (closed) return; closed = true; listeners.clear(); stop() },
    get statistics() { return { connected, subscribers: listeners.size, waiting: waiters.size, pending: !!pending, closed } },
  }
}
