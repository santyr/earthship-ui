import { randomUUID } from 'node:crypto'

// Producers pass prepared presentation values and the earliest source deadline.
// This owner never renews source clocks. Consumers receive immutable serialized
// envelopes, avoiding both shared-object mutation and per-client projection work.
export function createPresentationSnapshots({ now = Date.now, schedule = setTimeout, cancel = clearTimeout, maxScopes = 32, maxBytes = 131072, maxSubscribers = 64 } = {}) {
  for (const [value, ceiling] of [[maxScopes, 128], [maxBytes, 1048576], [maxSubscribers, 256]]) {
    if (!Number.isInteger(value) || value < 1 || value > ceiling) throw Error('Invalid presentation bound')
  }
  if (maxBytes < 1024) throw Error('Presentation payload budget too small')
  const epoch = randomUUID(), scopes = new Map()
  let timer = null, closed = false, subscribers = 0
  const expiryOwners = new Map()
  const nameValid = name => typeof name === 'string' && /^[a-z][a-z0-9-]{0,63}$/.test(name)
  function entry(name) {
    if (closed) throw Error('Presentation owner closed')
    if (!nameValid(name)) throw Error('Invalid presentation scope')
    let state = scopes.get(name)
    if (!state) {
      if (scopes.size >= maxScopes) throw Error('Presentation scope bound exceeded')
      state = { generation: 0, revision: 0, key: null, deadline: null, listeners: new Map(), wire: null }
      scopes.set(name, state)
      replace(name, state, { status: 'unavailable', reason: 'not-ready', data: null, provenance: null, validUntil: null })
    }
    return state
  }
  function prepare(name, state, content) {
    const key = JSON.stringify(content)
    if (key === state.key) return null
    const wire = JSON.stringify({ schema: 'earthship-presentation/v1', epoch, scope: name, revision: state.revision + 1, publishedAt: new Date(now()).toISOString(), ...content })
    if (Buffer.byteLength(wire) > maxBytes - (content.status !== 'unavailable' ? 256 : 0)) throw Error('Presentation payload bound exceeded')
    return { key, wire }
  }
  function commit(state, { key, wire }) {
    state.key = key; state.wire = wire; state.revision++
  }
  function notify(state, wire) {
    for (const [listener, stop] of [...state.listeners]) {
      if (state.listeners.get(listener) !== stop) continue
      try { listener(wire) } catch { stop() }
    }
  }
  function replace(name, state, content) {
    const update = prepare(name, state, content)
    if (!update) return false
    commit(state, update)
    notify(state, update.wire)
    return true
  }
  function expire() {
    if (closed) return
    let attempted
    for (const [name, state] of scopes) {
      if (state.deadline === null || now() < state.deadline) continue
      const owner = expiryOwners.get(name)
      // A display deadline can precede the producer timer. Recompute once for
      // the whole group, then expire anything still due. A synchronous listener
      // may read a different group while this one is publishing.
      if (owner && !owner.busy && !attempted?.has(owner)) {
        attempted ??= new Set()
        attempted.add(owner)
        owner.busy = true
        try { owner.refresh() } catch { /* Keep the normal expiry path. */ }
        finally { owner.busy = false }
        if (state.deadline === null || now() < state.deadline) continue
      }
      state.deadline = null
      const update = prepareExpired(name, state, expiryOwners.get(name)?.expiredFallback)
      if (update) { commit(state, update); notify(state, update.wire) }
    }
    arm()
  }
  function arm() {
    if (timer !== null) cancel(timer)
    timer = null
    let earliest = Infinity
    for (const state of scopes.values()) if (state.deadline !== null) earliest = Math.min(earliest, state.deadline)
    if (Number.isFinite(earliest)) {
      timer = schedule(expire, Math.max(1, Math.min(2147483647, earliest - now())))
      timer?.unref?.()
    }
  }
  function withdrawn(state, reason) {
    const previous = state.wire ? JSON.parse(state.wire) : {}
    return { status: 'unavailable', reason, data: null, provenance: previous.provenance ?? null, validUntil: previous.validUntil ?? null }
  }
  function unavailable(name, reason = 'source-unavailable', generation) {
    if (!['source-unavailable', 'source-expired', 'invalid-presentation'].includes(reason)) throw Error('Invalid unavailable reason')
    const state = entry(name)
    if (generation !== undefined && generation !== state.generation) return false
    state.deadline = null
    const changed = replace(name, state, withdrawn(state, reason))
    arm(); return changed
  }
  function prepareHistorical(name, state, value, reason) {
    try {
      return prepare(name, state, { status: 'stale', reason, data: value.data, provenance: value.provenance, validUntil: null })
    } catch {
      return prepare(name, state, withdrawn(state, 'invalid-presentation'))
    }
  }
  function prepareExpired(name, state, expiredFallback) {
    // Use the last validated display after a missed or failed reprojection.
    // Its historical envelope never carries a new source lease.
    let value
    try { value = expiredFallback?.(name) } catch { /* Withdraw if fallback is unavailable. */ }
    return value?.historical === true
      ? prepareHistorical(name, state, value, 'source-expired')
      : prepare(name, state, withdrawn(state, 'source-expired'))
  }
  function publishBatch(changes, { retryOnExpiry = false, expiredFallback } = {}) {
    if (!Array.isArray(changes) || !changes.length || changes.length > maxScopes
      || new Set(changes.map(change => change.name)).size !== changes.length) throw Error('Invalid presentation batch')
    const at = now()
    const updates = []
    for (const { name, value, generation, reason = 'source-unavailable' } of changes) {
      const state = entry(name)
      if (generation !== undefined && state.generation !== generation) return false
      const expiry = typeof value?.validUntil === 'string' ? Date.parse(value.validUntil) : NaN
      // A null result asks the grouped producer to try again before mutating
      // any scope. False still means a superseded or unchanged publication.
      if (retryOnExpiry && expiry <= at) return null
      let deadline = null, update
      if (value?.historical === true) {
        update = prepareHistorical(name, state, value, reason)
      } else if (expiry <= at) {
        update = prepareExpired(name, state, expiredFallback)
      } else if (value != null && expiry > at && value.data !== undefined && value.provenance != null) {
        try {
          update = prepare(name, state, { status: 'available', reason: null, data: value.data, provenance: value.provenance, validUntil: value.validUntil })
          deadline = expiry
        } catch {
          update = prepare(name, state, withdrawn(state, 'invalid-presentation'))
        }
      } else {
        const cause = value == null ? reason : !Number.isFinite(expiry) || expiry <= at ? 'source-expired' : 'invalid-presentation'
        if (!['source-unavailable', 'source-expired', 'invalid-presentation'].includes(cause)) throw Error('Invalid unavailable reason')
        update = prepare(name, state, withdrawn(state, cause))
      }
      updates.push({ name, state, deadline, update })
    }
    const commitAt = now()
    const expired = updates.filter(({ deadline }) => deadline !== null && deadline <= commitAt)
    if (expired.length && retryOnExpiry) return null
    for (const item of expired) {
      item.deadline = null
      item.update = prepareExpired(item.name, item.state, expiredFallback)
    }
    // Install the entire group before any listener can read another scope.
    for (const { state, deadline, update } of updates) {
      state.deadline = deadline
      if (update) commit(state, update)
    }
    arm()
    for (const { state, update } of updates) if (update && state.wire === update.wire) notify(state, update.wire)
    return updates.some(({ update }) => update !== null)
  }
  return {
    publishBatch,
    refreshOnExpiry(names, refresh, { expiredFallback } = {}) {
      if (closed || !Array.isArray(names) || !names.length || expiryOwners.size + names.length > maxScopes
        || !names.every(name => nameValid(name) && !expiryOwners.has(name)) || new Set(names).size !== names.length
        || typeof refresh !== 'function' || expiredFallback !== undefined && typeof expiredFallback !== 'function') {
        throw Error('Invalid presentation expiry owner')
      }
      const owner = { refresh, expiredFallback, busy: false }
      const registered = [...names]
      for (const name of registered) expiryOwners.set(name, owner)
      return () => {
        for (const name of registered) if (expiryOwners.get(name) === owner) expiryOwners.delete(name)
      }
    },
    begin(name) { return ++entry(name).generation },
    publish(name, { data, provenance, validUntil }, generation) {
      const state = entry(name)
      if (generation !== undefined && generation !== state.generation) return false
      const deadline = typeof validUntil === 'string' ? Date.parse(validUntil) : NaN
      if (!Number.isFinite(deadline) || deadline <= now()) return unavailable(name, 'source-expired')
      if (data === undefined || provenance == null) return unavailable(name, 'invalid-presentation')
      try {
        // Deadline and wire form one publication. Synchronous subscribers may
        // read this or another scope; they must not expire the new wire against
        // the previous publication's deadline during replace's notification.
        state.deadline = deadline
        const changed = replace(name, state, { status: 'available', reason: null, data, provenance, validUntil })
        arm(); return changed
      } catch (error) { unavailable(name, 'invalid-presentation'); throw error }
    },
    unavailable,
    read(name) { expire(); return entry(name).wire },
    subscribe(name, listener) {
      expire()
      const state = entry(name)
      if (typeof listener !== 'function' || state.listeners.has(listener)) throw Error('Unique presentation listener required')
      if (subscribers >= maxSubscribers) throw Error('Presentation subscriber bound exceeded')
      const stop = () => {
        if (state.listeners.get(listener) !== stop) return
        state.listeners.delete(listener)
        subscribers--
      }
      state.listeners.set(listener, stop); subscribers++
      try { listener(state.wire) } catch (error) { stop(); throw error }
      return stop
    },
    close() { if (closed) return; closed = true; expiryOwners.clear(); if (timer !== null) cancel(timer); timer = null; for (const state of scopes.values()) state.listeners.clear(); scopes.clear(); subscribers = 0 },
    get statistics() { return { scopes: scopes.size, subscribers, timerActive: timer !== null, closed } },
  }
}
