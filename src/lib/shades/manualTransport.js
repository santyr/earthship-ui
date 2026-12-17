// Explicit interactions and presentation liveness only. All request identities,
// capability checks, native conversion and adapter-result interpretation belong
// to the existing household server. Submission is never retried.
export function createManualShadeTransport({ fetchImpl = fetch, visibility = globalThis.document,
  schedule = setTimeout, cancel = clearTimeout, monotonic = () => performance.now() } = {}) {
  const listeners = new Set(), requests = new Set()
  let closed = false, epoch = 0, ticketId = null, poll = null, lease = null, reading = null
  let state = { snapshot: null, busy: false, command: null, message: '' }, key = ''
  const visible = () => !visibility?.hidden
  const later = (fn, ms) => { const t = schedule(fn, ms); t?.unref?.(); return t }
  function publish(update) {
    state = { ...state, ...update }
    const next = JSON.stringify([state.snapshot?.data, state.busy, state.command, state.message])
    if (next === key) return
    key = next; for (const listener of listeners) listener(state)
  }
  function stop() {
    epoch++; cancel(poll); cancel(lease); poll = lease = null
    for (const controller of requests) controller.abort()
  }
  async function request(path, body) {
    const controller = new AbortController(); requests.add(controller)
    const timer = later(() => controller.abort(), 45000)
    controller.signal.addEventListener('abort', () => cancel(timer), { once: true })
    let reader
    try {
      const response = await fetchImpl('/api/shades-interactions/v1/' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), cache: 'no-store', signal: controller.signal })
      if (response.status === 401) throw Object.assign(Error('Manual authentication required.'), { authentication: true })
      if (response.status === 404) throw Object.assign(Error('Ticket unavailable'), { expired: true })
      if (!response.ok || !response.body || Number(response.headers.get('content-length')) > 32768) throw Error('Manual response unavailable')
      reader = response.body.getReader(); const decoder = new TextDecoder(); let raw = '', bytes = 0
      while (true) { const { done, value } = await reader.read(); if (done) break; bytes += value.byteLength; if (bytes > 32768) throw Error('Response exceeds bound'); raw += decoder.decode(value, { stream: true }) }
      if (closed || controller.signal.aborted) throw Error('Transport stopped')
      return JSON.parse(raw + decoder.decode())
    } finally {  controller.abort(); requests.delete(controller); void reader?.cancel().catch(() => {}); reader?.releaseLock() }
  }
  function refresh() {
    if (closed || !listeners.size || !visible() || !ticketId || state.busy) return Promise.resolve()
    if (reading) return reading
    cancel(poll); poll = null
    const generation = epoch, id = ticketId, started = monotonic()
    let interval = 3000
    reading = request('view', { ticketId: id }).then(snapshot => {
      if (generation !== epoch || closed || !visible()) return
      if (snapshot.schema !== 'earthship-manual-shade-view/v1' || snapshot.ticketId !== id || typeof snapshot.data?.summary !== 'string'
        || !Array.isArray(snapshot.data.rows) || snapshot.data.rows.length > 26
        || !Number.isInteger(snapshot.leaseMs) || snapshot.leaseMs < 1 || snapshot.leaseMs > 5000
        || !Number.isInteger(snapshot.refreshAfterMs) || snapshot.refreshAfterMs < 1 || snapshot.refreshAfterMs > 3000) throw Error('Invalid manual view')
      const remaining = snapshot.leaseMs - Math.max(0, monotonic() - started)
      if (remaining <= 0) throw Error('Presentation expired in transit')
      interval = snapshot.refreshAfterMs; cancel(lease)
      publish({ snapshot, message: '' })
      lease = later(() => { lease = null; publish({ snapshot: null, message: 'Manual outcome unavailable · checking connection.' }) }, remaining)
    }).catch(error => {
      if (generation === epoch && error.expired) ticketId = null
      if (generation === epoch && !closed) { cancel(lease); lease = null; publish({ snapshot: null, message: 'Manual outcome unavailable · no retry was sent.' }) }
    }).finally(() => {
      reading = null
      if (!closed && listeners.size && visible() && ticketId && !state.busy) poll = later(() => { poll = null; void refresh() }, generation === epoch ? interval : 0)
    })
    return reading
  }
  function visibilityChanged() {
    stop(); publish({ snapshot: null, busy: false, command: null, message: ticketId ? 'Manual outcome unavailable · no retry was sent.' : '' })
    if (visible()) void refresh()
  }
  function reset() { stop(); ticketId = null; publish({ snapshot: null, busy: false, command: null, message: '' }) }
  return {
    subscribe(listener) {
      if (closed || listeners.size >= 8 || listeners.has(listener)) throw Error('Manual subscription unavailable')
      listeners.add(listener); listener(state)
      if (listeners.size === 1) visibility?.addEventListener('visibilitychange', visibilityChanged)
      return () => { listeners.delete(listener); if (!listeners.size) { visibility?.removeEventListener('visibilitychange', visibilityChanged); reset() } }
    },
    async submit(target, command) {
      if (closed || requests.size >= 8 || !listeners.size || !visible() || state.busy && (command !== 'STOP' || state.command === 'STOP')) return
      stop(); ticketId = null
      const generation = epoch, prefix = command === 'STOP' ? 'stop/' : ''
      publish({ snapshot: null, busy: true, command, message: 'Sending manual request…' })
      try {
        const ticket = await request(prefix + 'prepare', { targetId: target.id, contract: target.contract, command })
        if (generation !== epoch || closed) return
        if (ticket.schema !== 'earthship-manual-shade-ticket/v1' || !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(ticket.ticketId)) throw Error('Invalid ticket')
        ticketId = ticket.ticketId
        await request(prefix + 'submit', { ticketId })
      } catch (error) {
        if (generation === epoch && !closed) publish({ message: error.authentication ? error.message : 'Manual outcome unknown. No retry was sent.' })
      } finally {
        if (generation === epoch && !closed) { publish({ busy: false, command: null }); void refresh() }
      }
    },
    refresh, reset,
    close() { if (closed) return; closed = true; reset(); visibility?.removeEventListener('visibilitychange', visibilityChanged); listeners.clear() },
    get statistics() { return { requests: requests.size, subscribers: listeners.size, closed } },
  }
}
