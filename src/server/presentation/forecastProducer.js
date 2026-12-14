// One bounded acquisition and projection for every client. Historical weather
// is display-only and never participates in the current companion projections.
export function createForecastProducer({ reader, snapshots, projectPresentation, additionalScopes = [], companionViews = {}, lastWeather = null, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  if (!Array.isArray(additionalScopes) || additionalScopes.length > 24 || new Set(additionalScopes).size !== additionalScopes.length || additionalScopes.some(scope => scope !== 'shared-weather' && !/^forecast-(detail|verification)-[0-9]$/.test(scope))) throw Error('Invalid forecast detail scopes')
  const companions = Object.entries(companionViews)
  if (companions.some(([scope, project]) => !['energy-forecast', 'storage-forecast', 'thermal-model', 'shared-forecast-panels'].includes(scope) || typeof project !== 'function')) throw Error('Invalid companion forecast scopes')
  const weatherScopes = ['forecast-daily', 'forecast-hourly', ...additionalScopes]
  const scopes = [...weatherScopes, ...companions.map(([scope]) => scope)]
  const expiredFallback = lastWeather ? scope => lastWeather.read(scope) : undefined
  let running = false, startup = null, pending = null, poll = null, stopExpiryRefresh = null, latest = null, generations = {}
  const later = (fn, delay) => { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  function change(name, value, reason) {
    return { name, value, reason, generation: generations[name] }
  }
  function withdraw(reason) {
    latest = null
    snapshots.publishBatch(scopes.map(scope => change(scope, lastWeather?.read(scope) ?? null, reason)))
  }
  function project(retryOnExpiry = true) {
    if (!running || !latest) return
    const at = now(), lease = latest.acquiredAt + 30000
    if (at >= lease) { withdraw('source-expired'); return }
    function prepared(result) {
      if (!result) return null
      const deadline = Math.min(lease, Date.parse(result.validUntil), result.nextEvaluationAt ?? Infinity)
      return { data: result.data, provenance: result.provenance,
        validUntil: Number.isFinite(deadline) ? new Date(deadline).toISOString() : null }
    }
    let pendingViews, daily
    try {
      const result = projectPresentation(latest.state, { nowMs: at })
      daily = prepared(result)
      const data = result ? { 'forecast-daily': result.data, 'forecast-hourly': result.hourlyData, ...result.scopes } : {}
      pendingViews = weatherScopes.map(scope => data[scope] == null
        ? change(scope, null, result ? 'source-unavailable' : 'source-expired')
        : change(scope, { ...daily, data: data[scope] }))
    } catch {
      daily = null
      pendingViews = weatherScopes.map(scope => change(scope, null, 'invalid-presentation'))
    }
    const hasWeather = daily?.data?.days?.length > 0 && Date.parse(daily.validUntil) > at
    if (lastWeather) pendingViews = pendingViews.map(view => {
      if (hasWeather && (view.name !== 'shared-weather' || view.value)) return view
      const value = lastWeather.read(view.name)
      const reason = Date.parse(value?.provenance.sourceValidUntil) <= at ? 'source-expired' : view.reason
      return value ? { ...view, value, reason } : view
    })
    const dailySnapshot = daily?.data != null && Date.parse(daily.validUntil) > at ? { ...daily, status: 'available' } : null
    for (const [scope, prepareView] of companions) {
      try {
        const value = prepared(prepareView(latest.state, { nowMs: at, dailySnapshot }))
        // A current envelope can describe unavailable thermal products. Preserve
        // the last trajectory in that case, while withdrawing any live advice.
        const current = scope === 'thermal-model' && value?.data.card?.state !== 'ready' ? null : value
        const retained = current ?? lastWeather?.read(scope) ?? value
        const reason = Date.parse(retained?.provenance.sourceValidUntil) <= at ? 'source-expired' : 'source-unavailable'
        pendingViews.push(change(scope, retained, reason))
      } catch {
        pendingViews.push(change(scope, lastWeather?.read(scope) ?? null, 'invalid-presentation'))
      }
    }
    // A clock boundary can pass while preparing or serializing the group.
    // Re-evaluate once from the same acquisition at the current server clock.
    if (snapshots.publishBatch(pendingViews, { retryOnExpiry, expiredFallback }) === null) return project(false)
    lastWeather?.remember(pendingViews.filter(({ name, value }) => (hasWeather || !weatherScopes.includes(name))
      && Date.parse(value?.validUntil) > now()))
  }
  let stopChanges = null, changed = false, lastRead = -Infinity
  function armPoll() {
    cancel(poll)
    const delay = changed ? Math.min(5000, Math.max(100, lastRead + 5000 - now())) : 15000
    poll = later(() => { poll = null; void refresh() }, delay)
  }
  function onChange() {
    if (!running || changed) return
    changed = true
    if (!pending && !startup) armPoll()
  }
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    cancel(poll); poll = null
    changed = false
    lastRead = now()
    generations = Object.fromEntries(scopes.map(scope => [scope, snapshots.begin(scope)]))
    pending = Promise.resolve().then(async () => {
      try {
        const acquiredAt = now(), state = await reader.read()
        if (!running || changed) return
        latest = { state, acquiredAt }; project()
      } catch {
        if (running && !changed) withdraw('source-unavailable')
      } finally {
        pending = null
        if (running) armPoll()
      }
    })
    return pending
  }
  return {
    start() {
      if (running) return startup ?? pending ?? Promise.resolve()
      stopExpiryRefresh = snapshots.refreshOnExpiry(scopes, project, { expiredFallback })
      running = true
      stopChanges = reader.onChange?.(onChange)
      if (!lastWeather) return refresh()
      startup = lastWeather.load().then(() => {
        if (!running) return
        if (scopes.some(scope => lastWeather.read(scope))) withdraw('source-unavailable')
        return refresh()
      }).finally(() => { startup = null })
      return startup
    },
    refresh,
    close() { running = false; stopChanges?.(); stopChanges = null; stopExpiryRefresh?.(); stopExpiryRefresh = null; cancel(poll); poll = null; latest = null },
  }
}
