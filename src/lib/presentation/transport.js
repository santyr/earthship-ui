// One bounded connection for the active prepared scopes. Separate EventSources
// per scope exhaust HTTP/1 browser connections and starve chart/control reads.
// Only framing, ordering, interaction lifetime and transport liveness live here.
export function createPresentationTransport({ EventSourceClass = globalThis.EventSource, visibility = globalThis.document,
  fetchImpl = globalThis.fetch, schedule = setTimeout, cancel = clearTimeout, monotonic = () => performance.now() } = {}) {
  const entries = new Map()
  const compactScopes = new Set(['forecast-daily', 'forecast-hourly', 'shared-weather', 'energy-forecast', 'storage-forecast', 'thermal-model', 'shared-temperature-difference', 'shared-earthship-observations', 'shared-weather-extrema', 'shared-solar-runtime', 'shared-overview-battery', 'shared-overview-weather', 'shared-overview-solar'])
  const acquisitionScopes = new Set(['controls', 'shade-policy'])
  compactScopes.add('household-advice-header')
  const compatibilityScopes = new Set(['solar-summary', 'solar-outlook', 'shade-policy', 'skylights', 'energy-outlook', 'household-advice-header', 'home-metrics', 'home-sparklines', 'energy-live', 'earthship-live', 'shared-weather-summary'])
  const headerScopes = new Set(['connection-status', 'telemetry-alerts'])
  const unsupported = new Set()
  let compactVersion = 7, replayBatchSupported = true
  let disposed = false, channel = null, watchdog = null, retry = null, reconfigureQueued = false
  let capabilityProbe = null, livenessDeadline = 0
  const selectedScopes = () => [...entries.keys()].filter(scope => !unsupported.has(scope)).sort()
  function stopCapabilityProbe() {
    const probe = capabilityProbe; capabilityProbe = null
    if (probe) { cancel(probe.timer); probe.controller.abort() }
  }
  function scheduleWatchdog(delay) {
    const timer = schedule(() => {
      if (watchdog !== timer) return
      watchdog = null
      if (!channel) return
      const remaining = livenessDeadline - monotonic()
      if (remaining > 0) scheduleWatchdog(Math.ceil(remaining))
      else channel.fail()
    }, delay)
    watchdog = timer
  }
  function alive() {
    // A valid transport frame extends liveness without replacing the timer.
    // The original timer checks the current deadline before declaring a loss.
    livenessDeadline = monotonic() + 45000
    if (watchdog === null) scheduleWatchdog(45000)
  }
  function stop(preserveWatchdog = false) {
    const current = channel; channel = null; current?.source?.close()
    if (!preserveWatchdog) { cancel(watchdog); watchdog = null; livenessDeadline = 0 }
    cancel(retry); retry = null
    stopCapabilityProbe()
  }
  function releaseEmpty(entry) {
    if (entry.listeners.size) return
    if (entries.get(entry.scope) === entry) entries.delete(entry.scope)
    entry.value = null
    if (!entries.size) stop()
    else reconfigure()
  }
  function notify(entry, value) {
    entry.value = value
    for (const listener of [...entry.listeners]) { try { listener(value) } catch { entry.listeners.delete(listener) } }
    releaseEmpty(entry)
  }
  function withdraw(connection) {
    for (const entry of [...entries.values()]) notify(entry, {
      connection: unsupported.has(entry.scope) ? 'unsupported' : connection,
      snapshot: null,
    })
  }
  function reconfigure() {
    if (disposed || visibility?.hidden || reconfigureQueued) return
    reconfigureQueued = true
    // Scope mounts/unmounts in one render turn produce one stream replacement.
    queueMicrotask(() => {
      reconfigureQueued = false
      if (disposed || visibility?.hidden || !entries.size || retry !== null || capabilityProbe) return
      const selected = selectedScopes()
      if (channel && JSON.stringify(selected) === channel.key) return
      // Changing selected scopes is not loss of the existing prepared views.
      // Preserve their identity/order and the current liveness deadline so
      // modal teardown cannot destroy its focus return target or renew a lease.
      stop(true); start()
    })
  }
  function start() {
    if (disposed || visibility?.hidden || !entries.size || channel || retry !== null || capabilityProbe) return
    const selected = selectedScopes()
    if (!selected.length) return
    const ordering = new Map(selected.flatMap(scope => {
      const snapshot = entries.get(scope).value.snapshot
      return snapshot ? [[scope, { epoch: snapshot.epoch, revision: snapshot.revision }]] : []
    }))
    const current = { source: null, scopes: new Set(selected), ordering, key: JSON.stringify(selected), fail: null }
    const awaitingReplay = new Set(selected)
    const compactMode = compactVersion >= 7 && selected.includes('shade-policy') ? '7'
      : compactVersion >= 6 && selected.includes('home-sparklines') ? '6'
      : compactVersion >= 5 && selected.includes('controls') ? '5'
      : compactVersion >= 4 && selected.some(scope => headerScopes.has(scope)) ? '4'
      : compactVersion >= 3 && selected.some(scope => acquisitionScopes.has(scope)) ? '3'
      : compactVersion >= 2 && selected.includes('controls') ? '2'
        : compactVersion >= 1 && selected.some(scope => compactScopes.has(scope)) ? '1' : ''
    const compact = Boolean(compactMode)
    const requestBatch = replayBatchSupported && Number(compactMode) >= 3 && selected.length > 1 && selected.includes('controls')
    channel = current
    function fallback() {
      // Negotiating an older protocol provides no evidence of liveness.
      // Keep the original deadline, or withdraw before retrying on expiry.
      const expired = livenessDeadline > 0 && monotonic() >= livenessDeadline
      stop(!expired)
      if (expired) withdraw('unavailable')
      start()
    }
    function failed() {
      if (channel !== current) return
      if (Number(compactMode) >= 4 && awaitingReplay.size === selected.length) {
        compactVersion = Number(compactMode) - 1
        return fallback()
      }
      if (requestBatch && awaitingReplay.size === selected.length) {
        replayBatchSupported = false
        return fallback()
      }
      // A tab with newer assets can reconnect after a server rollback.
      if (compact && awaitingReplay.size === selected.length) compactVersion = Number(compactMode) - 1
      const candidates = awaitingReplay.size === selected.length ? selected.filter(scope => compatibilityScopes.has(scope) || /^shared-weather-hour-[0-9]$/.test(scope)) : []
      stop(); withdraw('unavailable')
      const later = () => {
        if (!disposed && !visibility?.hidden && entries.size) retry = schedule(() => { retry = null; start() }, 5000)
      }
      if (candidates.length) {
        probeScopes(candidates, later)
      } else later()
    }
    current.fail = failed
    const url = selected.length === 1 ? `/api/presentation/v1/${selected[0]}/events${compact ? '?compact=' + compactMode : ''}`
      : '/api/presentation/v1/events?' + new URLSearchParams({ scopes: selected.join(','), ...(compact ? { compact: compactMode } : {}), ...(requestBatch ? { batch: '1' } : {}) })
    try { current.source = new EventSourceClass(url) } catch { failed(); return }
    current.source.addEventListener('heartbeat', () => { if (channel === current && !awaitingReplay.size) alive() })
    if (compact) current.source.addEventListener('presentation-lease', event => {
      if (channel !== current) return
      try {
        if (typeof event.data !== 'string' || event.data.length > (Number(compactMode) >= 3 ? 2048 : 1024)) throw Error('Oversized presentation lease')
        const { schema, scope, epoch, revision, publishedAt, validUntil, provenance } = JSON.parse(event.data)
        const entry = entries.get(scope)
        const previous = entry?.value.snapshot
        const published = Date.parse(publishedAt), deadline = Date.parse(validUntil)
        const acquisition = Number(compactMode) >= 3 && acquisitionScopes.has(scope)
          || Number(compactMode) >= 4 && headerScopes.has(scope)
        const validProvenance = acquisition ? provenance && typeof provenance === 'object' && !Array.isArray(provenance) : provenance === undefined
        if (schema !== 'earthship-presentation/v1' || !current.scopes.has(scope) || !(compactScopes.has(scope) || acquisition) || awaitingReplay.has(scope)
          || !validProvenance
          || previous?.status !== 'available' || previous.epoch !== epoch || !Number.isSafeInteger(revision) || revision !== previous.revision + 1
          || !Number.isFinite(published) || !Number.isFinite(deadline) || deadline <= published) throw Error('Invalid presentation lease')
        current.ordering.set(scope, { epoch, revision })
        entry.value = { connection: 'connected', snapshot: { ...previous, revision, publishedAt, validUntil, ...(acquisition ? { provenance } : {}) } }
        if (!awaitingReplay.size) alive()
      } catch { failed() }
    })
    function validSnapshot(snapshot) {
      return snapshot?.schema === 'earthship-presentation/v1' && current.scopes.has(snapshot.scope) && typeof snapshot.epoch === 'string'
        && Number.isSafeInteger(snapshot.revision) && snapshot.revision >= 1 && ['available', 'stale', 'unavailable'].includes(snapshot.status)
    }
    function acceptSnapshot(snapshot) {
      const previous = current.ordering.get(snapshot.scope)
      const sameEpoch = previous?.epoch === snapshot.epoch
      if (sameEpoch && snapshot.revision < previous.revision) return false
      // A replacement stream owes one current snapshot for every requested scope.
      awaitingReplay.delete(snapshot.scope)
      if (!sameEpoch || snapshot.revision !== previous.revision) {
        current.ordering.set(snapshot.scope, { epoch: snapshot.epoch, revision: snapshot.revision })
        const entry = entries.get(snapshot.scope)
        if (entry) notify(entry, { connection: 'connected', snapshot })
      }
      return true
    }
    current.source.addEventListener('presentation', event => {
      if (channel !== current) return
      try {
        if (typeof event.data !== 'string' || event.data.length > 131072) throw Error('Oversized presentation')
        const snapshot = JSON.parse(event.data)
        if (!validSnapshot(snapshot)) throw Error('Invalid presentation')
        if (acceptSnapshot(snapshot) && channel === current && !awaitingReplay.size) alive()
      } catch { failed() }
    })
    if (Number(compactMode) >= 5) current.source.addEventListener('presentation-control-patch', event => {
      if (channel !== current) return
      try {
        if (typeof event.data !== 'string' || event.data.length > 16384) throw Error('Oversized control patch')
        const { schema, scope, epoch, revision, publishedAt, validUntil, provenance, controls } = JSON.parse(event.data)
        const previous = entries.get(scope)?.value.snapshot
        const rows = previous?.data?.controls
        const published = Date.parse(publishedAt), deadline = Date.parse(validUntil)
        if (schema !== 'earthship-presentation/v1' || scope !== 'controls' || !current.scopes.has(scope) || awaitingReplay.has(scope)
          || previous?.status !== 'available' || previous.epoch !== epoch || !Number.isSafeInteger(revision) || revision !== previous.revision + 1
          || !Number.isFinite(published) || !Number.isFinite(deadline) || deadline <= published
          || !provenance || typeof provenance !== 'object' || Array.isArray(provenance)
          || !Array.isArray(rows) || !Array.isArray(controls) || !controls.length || controls.length >= rows.length || rows.length > 16) {
          throw Error('Invalid control patch')
        }
        const changes = new Map(controls.map(row => [row?.id, row]))
        if (changes.size !== controls.length || controls.some(row => typeof row?.id !== 'string' || !rows.some(prior => prior.id === row.id))) {
          throw Error('Unknown control patch row')
        }
        const snapshot = { ...previous, revision, publishedAt, validUntil, provenance,
          data: { ...previous.data, controls: rows.map(row => changes.get(row.id) ?? row) } }
        if (acceptSnapshot(snapshot) && channel === current && !awaitingReplay.size) alive()
      } catch { failed() }
    })
    if (Number(compactMode) >= 6) current.source.addEventListener('presentation-sparkline-tail', event => {
      if (channel !== current) return
      try {
        if (typeof event.data !== 'string' || event.data.length > 16384) throw Error('Oversized sparkline update')
        const { schema, scope, epoch, revision, publishedAt, validUntil, provenance, history } = JSON.parse(event.data)
        const previous = entries.get(scope)?.value.snapshot
        const charts = previous?.data?.history
        const published = Date.parse(publishedAt), deadline = Date.parse(validUntil)
        const names = ['outdoorSpark', 'indoorSpark', 'pressureSpark']
        if (schema !== 'earthship-presentation/v1' || scope !== 'home-sparklines' || !current.scopes.has(scope) || awaitingReplay.has(scope)
          || previous?.status !== 'available' || previous.epoch !== epoch || !Number.isSafeInteger(revision) || revision !== previous.revision + 1
          || !Number.isFinite(published) || !Number.isFinite(deadline) || deadline <= published
          || !provenance || typeof provenance !== 'object' || Array.isArray(provenance)
          || !history || Object.keys(history).length !== names.length || !names.every(name => {
            const next = history[name]
            return Array.isArray(charts?.[name]?.points) && next && typeof next === 'object' && !Array.isArray(next)
              && !Object.hasOwn(next, 'points') && Array.isArray(next.tail) && next.tail.length <= 2
          })) throw Error('Invalid sparkline update')
        const prepared = Object.fromEntries(names.map(name => [name, { ...history[name], points: charts[name].points }]))
        const snapshot = { ...previous, revision, publishedAt, validUntil, provenance, data: { history: prepared } }
        if (acceptSnapshot(snapshot) && channel === current && !awaitingReplay.size) alive()
      } catch { failed() }
    })
    if (requestBatch) current.source.addEventListener('presentation-batch', event => {
      if (channel !== current) return
      try {
        if (awaitingReplay.size !== selected.length || typeof event.data !== 'string' || event.data.length > 131072) throw Error('Unexpected presentation batch')
        const initial = JSON.parse(event.data)
        if (!Array.isArray(initial) || initial.length !== selected.length || !initial.every(validSnapshot)
          || new Set(initial.map(snapshot => snapshot.scope)).size !== selected.length) throw Error('Invalid presentation batch')
        for (const snapshot of initial) acceptSnapshot(snapshot)
        if (channel === current && !awaitingReplay.size) alive()
      } catch { failed() }
    })
    current.source.addEventListener('error', failed)
    if (watchdog === null) alive()
  }
  function probeScopes(candidates, done) {
    const controller = new AbortController()
    const probe = { controller, timer: schedule(() => controller.abort(), 3000) }
    capabilityProbe = probe
    // A failed stream alone cannot distinguish rollback from a network outage.
    // A definite 404 selects compatibility for this document.
    Promise.allSettled(candidates.map(async scope => {
      const response = await fetchImpl('/api/presentation/v1/' + scope, {
        method: 'HEAD', cache: 'no-store', signal: controller.signal,
      })
      if (capabilityProbe !== probe || response.status !== 404) return
      unsupported.add(scope)
      const entry = entries.get(scope)
      if (entry) notify(entry, { connection: 'unsupported', snapshot: null })
    })).finally(() => {
      if (capabilityProbe !== probe) return
      stopCapabilityProbe()
      done()
    })
  }
  function changed() {
    if (visibility?.hidden) { stop(); withdraw('hidden') }
    else if (!channel) { withdraw('connecting'); start() }
  }
  visibility?.addEventListener('visibilitychange', changed)
  return {
    scope(scope) {
      if (typeof scope !== 'string' || !/^[a-z][a-z0-9-]{0,63}$/.test(scope)) throw Error('Invalid presentation scope')
      return { subscribe(listener) {
        if (disposed) throw Error('Presentation transport closed')
        if (typeof listener !== 'function') throw Error('Invalid presentation subscription')
        let entry = entries.get(scope), added = false
        if (!entry) {
          if (entries.size >= 32) throw Error('Presentation scope limit')
          const connection = unsupported.has(scope) ? 'unsupported' : visibility?.hidden ? 'hidden' : 'connecting'
          entry = { scope, listeners: new Set(), value: { connection, snapshot: null } }
          entries.set(scope, entry); added = true
        }
        if (entry.listeners.has(listener) || entry.listeners.size >= 64) throw Error('Invalid presentation subscription')
        try { listener(entry.value) } catch (error) { releaseEmpty(entry); throw error }
        entry.listeners.add(listener)
        if (added) reconfigure()
        let removed = false
        return () => { if (removed) return; removed = true; entry.listeners.delete(listener); releaseEmpty(entry) }
      } }
    },
    close() {
      disposed = true; visibility?.removeEventListener('visibilitychange', changed); stop()
      for (const entry of entries.values()) { entry.listeners.clear(); entry.value = null }
      entries.clear()
    },
    get statistics() { return { scopes: entries.size, sourceActive: channel !== null, timers: Number(watchdog !== null) + Number(retry !== null) + Number(capabilityProbe !== null), closed: disposed } },
  }
}
