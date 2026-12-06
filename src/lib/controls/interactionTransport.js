const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
// Transport only: opaque explicit-interaction references and prepared server data.
// No source clocks, outcome expiry, control eligibility or alert sorting live here.
export function createControlInteractionTransport({ fetchImpl = fetch, visibility = globalThis.document,
  schedule = setTimeout, cancel = clearTimeout, monotonic = () => performance.now() } = {}) {
  const listeners = new Set(), ticketIds = new Set(), requests = new Set()
  let value = { connection: 'idle', snapshot: null }, published = '', closed = false, epoch = 0
  let poll = null, lease = null, pending = null, viewController = null, actions = 0
  const visible = () => !visibility?.hidden
  const notify = next => {
    if (next.connection === value.connection && next.snapshot === null && value.snapshot === null) return
    value = next
    const key = JSON.stringify([next.connection, next.snapshot?.data ?? null, next.snapshot?.provenance ?? null])
    if (key === published) return
    published = key
    for (const listener of [...listeners]) listener(value)
  }
  const later = (fn, delay) => { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  async function post(path, input, timeoutMs, controller = new AbortController(), signal) {
    const abort = () => controller.abort()
    if (closed || signal?.aborted) throw Error('Interaction transport unavailable')
    signal?.addEventListener('abort', abort, { once: true })
    requests.add(controller)
    const timer = later(abort, timeoutMs)
    const clearTimeoutOnAbort = () => cancel(timer)
    controller.signal.addEventListener('abort', clearTimeoutOnAbort, { once: true })
    let reader
    try {
      const body = JSON.stringify(input)
      if (new TextEncoder().encode(body).byteLength > 2048) throw Error('Interaction request exceeds bound')
      const response = await fetchImpl('/api/controls/v1/' + path, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body, signal: controller.signal })
      if (!response.ok || !response.body || Number(response.headers.get('content-length')) > 32768) throw Error('Interaction response unavailable')
      reader = response.body.getReader(); const decoder = new TextDecoder(); let text = '', bytes = 0
      while (true) {
        const { value: chunk, done } = await reader.read(); if (done) break
        bytes += chunk.byteLength; if (bytes > 32768) throw Error('Interaction response exceeds bound')
        text += decoder.decode(chunk, { stream: true })
      }
      if (controller.signal.aborted || closed) throw Error('Interaction request cancelled')
      return JSON.parse(text + decoder.decode())
    } finally {
      controller.abort(); void reader?.cancel().catch(() => {}); reader?.releaseLock()
      requests.delete(controller); signal?.removeEventListener('abort', abort)
    }
  }
  function stopView() { epoch++; cancel(poll); cancel(lease); poll = lease = null; viewController?.abort() }
  function refresh() {
    if (closed || !listeners.size || !visible() || !ticketIds.size) return Promise.resolve()
    if (pending) return pending
    cancel(poll); poll = null
    const generation = epoch, sentIds = [...ticketIds], started = monotonic(), controller = new AbortController()
    viewController = controller
    pending = post('view', { ticketIds: sentIds }, 10000, controller).then(snapshot => {
      if (closed || generation !== epoch || !visible()) return
      if (snapshot.schema !== 'earthship-control-view/v1' || !snapshot.data || !Array.isArray(snapshot.data.activeTicketIds)
        || snapshot.data.activeTicketIds.length > 32 || snapshot.data.activeTicketIds.some(id => !sentIds.includes(id))
        || !Number.isInteger(snapshot.leaseMs) || snapshot.leaseMs < 1 || snapshot.leaseMs > 15000
        || !Number.isInteger(snapshot.refreshAfterMs) || snapshot.refreshAfterMs < 1 || snapshot.refreshAfterMs > 5000) throw Error('Invalid control view')
      // References created during this read were not part of its request and
      // cannot be dropped by its earlier view of the server's ticket set.
      for (const id of sentIds) if (!snapshot.data.activeTicketIds.includes(id)) ticketIds.delete(id)
      const remaining = snapshot.leaseMs - Math.max(0, monotonic() - started)
      cancel(lease); lease = null
      if (!ticketIds.size) { notify({ connection: 'idle', snapshot: null }); return }
      if (remaining <= 0) { notify({ connection: 'unavailable', snapshot: null }); poll = later(refresh, 1000); return }
      notify({ connection: 'connected', snapshot })
      lease = later(() => { lease = null; notify({ connection: 'unavailable', snapshot: null }) }, remaining)
      poll = later(() => { poll = null; void refresh() }, Math.min(snapshot.refreshAfterMs, remaining))
    }).catch(() => {
      if (closed || generation !== epoch || !visible()) return
      cancel(lease); lease = null; notify({ connection: 'unavailable', snapshot: null })
      poll = later(() => { poll = null; void refresh() }, 5000)
    }).finally(() => {
      pending = null
      if (viewController === controller) viewController = null
      if (!closed && listeners.size && visible() && ticketIds.size && generation !== epoch && poll === null) poll = later(() => { poll = null; void refresh() }, 0)
    })
    return pending
  }
  function changed() {
    stopView()
    if (!visible()) { notify({ connection: 'hidden', snapshot: null }); return }
    if (!ticketIds.size) { notify({ connection: 'idle', snapshot: null }); return }
    notify({ connection: 'connecting', snapshot: null })
    void refresh()
  }
  return {
    subscribe(listener) {
      if (closed || typeof listener !== 'function' || listeners.has(listener) || listeners.size >= 64) throw Error('Control subscription unavailable')
      listener(value); listeners.add(listener)
      if (listeners.size === 1) { visibility?.addEventListener('visibilitychange', changed); changed() }
      let stopped = false
      return () => { if (stopped) return; stopped = true; listeners.delete(listener); if (!listeners.size) { visibility?.removeEventListener('visibilitychange', changed); stopView(); notify({ connection: 'unavailable', snapshot: null }) } }
    },
    async submit(controlId, commandContract, { signal } = {}) {
      if (closed || !listeners.size || !visible() || actions >= 8 || ticketIds.size + actions >= 32) return { phase: 'unknown', reason: 'Interaction transport unavailable' }
      actions++
      try {
        const prepared = await post('prepare', { controlId, commandContract }, 10000, undefined, signal)
        if (!UUID.test(prepared.ticketId ?? '') || prepared.status !== 'ready' || prepared.prepared?.id !== controlId || prepared.prepared?.commandContract !== commandContract) throw Error('Invalid interaction ticket')
        ticketIds.add(prepared.ticketId)
        const result = await post('submit', { ticketId: prepared.ticketId }, 45000, undefined, signal)
        if (result.ticketId !== prepared.ticketId || !['confirmed', 'accepted', 'error', 'unknown'].includes(result.outcome?.phase)) throw Error('Interaction outcome unavailable')
        return { phase: result.outcome.phase, reason: result.outcome.reason ?? '' }
      } catch { return { phase: 'unknown', reason: 'Interaction response unavailable' } }
      finally { actions--; if (!closed && listeners.size) changed() }
    },
    refresh,
    close() { if (closed) return; closed = true; visibility?.removeEventListener('visibilitychange', changed); stopView(); for (const request of requests) request.abort(); listeners.clear(); ticketIds.clear(); value = { connection: 'unavailable', snapshot: null } },
    get statistics() { return { subscribers: listeners.size, tickets: ticketIds.size, requests: requests.size, actions, closed } },
  }
}
