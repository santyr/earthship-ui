// Transport only. Preference direction, eligibility and durable confirmation are
// prepared by the existing server owner. Explicit interactions are never retried.
export function createShadePolicyTransport({ fetchImpl = fetch, visibility = globalThis.document, connectivity = globalThis.window,
  schedule = setTimeout, cancel = clearTimeout, monotonic = () => performance.now(), pollPresentation = () => true } = {}) {
  const listeners = new Set(), requests = new Set()
  let state = { connection: 'connecting', snapshot: null, busy: false }, key = '', closed = false
  let read = null, readController = null, poll = null, lease = null, epoch = 0, busy = false
  const visible = () => !visibility?.hidden
  const later = (fn, ms) => { const timer = schedule(fn, ms); timer?.unref?.(); return timer }
  function publish(connection, snapshot = null) {
    state = { connection, snapshot, busy }
    const nextKey = JSON.stringify([connection, snapshot?.data, busy])
    if (nextKey === key) return
    key = nextKey; for (const listener of listeners) listener(state)
  }
  function stopRead() { epoch++; cancel(poll); cancel(lease); poll = lease = null; readController?.abort() }
  async function request(path, controller, body) {
    requests.add(controller)
    const timer = later(() => controller.abort(), body ? 65000 : 30000)
    controller.signal.addEventListener('abort', () => cancel(timer), { once: true })
    let reader
    try {
      const response = await fetchImpl('/api/shades-policy/' + path, {
        method: body ? 'POST' : 'GET', headers: { Accept: 'application/json', ...(body ? { 'Content-Type': 'application/json' } : {}) },
        ...(body ? { body: JSON.stringify(body) } : {}), cache: 'no-store', signal: controller.signal,
      })
      if (!response.ok || !response.body || Number(response.headers.get('content-length')) > 32768) throw Error('Policy unavailable')
      reader = response.body.getReader(); const decoder = new TextDecoder(); let text = '', bytes = 0
      while (true) {
        const { value, done } = await reader.read(); if (done) break
        bytes += value.byteLength; if (bytes > 32768) throw Error('Policy response exceeds bound')
        text += decoder.decode(value, { stream: true })
      }
      if (closed || controller.signal.aborted) throw Error('Policy transport closed')
      const snapshot = JSON.parse(text + decoder.decode())
      if (snapshot.schema !== 'earthship-shade-policy-view/v1' || snapshot.data?.schema !== 'earthship-shade-policy-presentation/v1'
        || !Array.isArray(snapshot.data.controls) || snapshot.data.controls.length !== 4
        || !Number.isInteger(snapshot.leaseMs) || snapshot.leaseMs < 1 || snapshot.leaseMs > 5000
        || !Number.isInteger(snapshot.refreshAfterMs) || snapshot.refreshAfterMs < 1 || snapshot.refreshAfterMs > 3000) throw Error('Invalid policy presentation')
      return snapshot
    } finally {
      controller.abort(); void reader?.cancel().catch(() => {}); reader?.releaseLock(); requests.delete(controller)
    }
  }
  function accept(snapshot, started) {
    const remaining = snapshot.leaseMs - Math.max(0, monotonic() - started)
    cancel(lease)
    if (remaining <= 0) { publish('unavailable'); return }
    publish('connected', snapshot)
    lease = later(() => { lease = null; publish('unavailable') }, remaining)
  }
  function refresh() {
    if (closed || !listeners.size || !visible() || busy || !pollPresentation()) return Promise.resolve()
    if (read) return read
    cancel(poll); poll = null
    const generation = epoch, started = monotonic(), controller = new AbortController(); readController = controller
    let interval = 3000
    read = request('presentation', controller).then(snapshot => {
      if (generation !== epoch || closed || !visible()) return
      interval = snapshot.refreshAfterMs; accept(snapshot, started)
    }).catch(() => { if (generation === epoch && !closed && visible()) publish('unavailable') })
      .finally(() => {
        read = null; if (readController === controller) readController = null
        if (!closed && listeners.size && visible() && !busy && pollPresentation() && poll === null) poll = later(() => { poll = null; void refresh() }, generation === epoch ? interval : 0)
      })
    return read
  }
  function visibilityChanged() { stopRead(); publish(visible() ? 'connecting' : 'hidden'); if (visible()) void refresh() }
  return {
    subscribe(listener) {
      if (closed || listeners.size >= 8 || listeners.has(listener)) throw Error('Policy subscription unavailable')
      listener(state); listeners.add(listener)
      if (listeners.size === 1) { visibility?.addEventListener('visibilitychange', visibilityChanged); connectivity?.addEventListener('online', visibilityChanged); void refresh() }
      let stopped = false
      return () => { if (stopped) return; stopped = true; listeners.delete(listener); if (!listeners.size) { visibility?.removeEventListener('visibilitychange', visibilityChanged); connectivity?.removeEventListener('online', visibilityChanged); stopRead(); publish('unavailable') } }
    },
    async submit(zone, contract) {
      if (closed || busy || !listeners.size || !visible() || typeof zone !== 'string' || zone.length > 32 || !/^[0-9a-f]{64}$/.test(contract ?? '')) return { phase: 'unknown', reason: 'Policy transport unavailable' }
      busy = true; stopRead(); publish('connecting')
      const controller = new AbortController(), started = monotonic(), generation = epoch
      try {
        const snapshot = await request('interaction', controller, { zone, contract })
        if (snapshot.outcome?.phase !== 'confirmed') throw Error('Save unconfirmed')
        if (pollPresentation() && visible() && !closed && generation === epoch) accept(snapshot, started)
        return { phase: 'confirmed' }
      } catch { if (!closed) publish(visible() ? 'unavailable' : 'hidden'); return { phase: 'unknown', reason: 'Save not confirmed — checking policy again' } }
      finally {
        busy = false
        if (!closed) { publish(state.connection, state.snapshot); void refresh() }
      }
    },
    refresh,
    close() { if (closed) return; closed = true; stopRead(); visibility?.removeEventListener('visibilitychange', visibilityChanged); connectivity?.removeEventListener('online', visibilityChanged); for (const controller of requests) controller.abort(); listeners.clear(); state = { connection: 'unavailable', snapshot: null, busy: false } },
    get statistics() { return { subscribers: listeners.size, requests: requests.size, busy, closed } },
  }
}
