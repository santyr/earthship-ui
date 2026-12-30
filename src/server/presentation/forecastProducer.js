import { ENERGY_ANALYTICS_MAX_BYTES } from '../../lib/energy/analyticsResult.js'
import { prepareEnergyAnalytics } from './energyAnalytics.js'

// One bounded acquisition and projection for every client. Historical weather
// is display-only and never participates in the current companion projections.
export function createForecastProducer({ reader, snapshots, projectPresentation, projectAdvice = null, readAnalytics = null, additionalScopes = [], companionViews = {}, lastWeather = null, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  if (!Array.isArray(additionalScopes) || additionalScopes.length > 24 || new Set(additionalScopes).size !== additionalScopes.length || additionalScopes.some(scope => scope !== 'shared-weather' && !/^forecast-(detail|verification)-[0-9]$/.test(scope))) throw Error('Invalid forecast detail scopes')
  const companions = Object.entries(companionViews)
  if (companions.some(([scope, project]) => !['energy-forecast', 'storage-forecast', 'thermal-model', 'shared-forecast-panels', 'solar-outlook'].includes(scope) || typeof project !== 'function')) throw Error('Invalid companion forecast scopes')
  const weatherScopes = ['forecast-daily', 'forecast-hourly', ...additionalScopes]
  const scopes = [...weatherScopes, ...(readAnalytics ? ['energy-analytics'] : []), ...(projectAdvice ? ['forecast-advice'] : []), ...companions.map(([scope]) => scope)]
  // Keep comparisons tied to a current confirmed issue. Only the original
  // retained families may be presented as previously issued forecasts.
  const currentOnly = new Set(['forecast-advice', 'energy-analytics', 'solar-outlook'])
  const historical = scope => currentOnly.has(scope) ? null : lastWeather?.read(scope)
  const expiredFallback = lastWeather ? historical : undefined
  let running = false, startup = null, pending = null, poll = null, stopExpiryRefresh = null, latest = null, generations = {}
  const later = (fn, delay) => { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  function change(name, value, reason) {
    return { name, value, reason, generation: generations[name] }
  }
  // Accounting has its own lease. Its asynchronous Item read must neither
  // block the forecast batch nor retain the core from the start of the read.
  let report = null, reportPoll = null
  function analyticsChange(at) {
    try {
      const current = latest && at < latest.acquiredAt + 30000
      const fresh = report && at < report.until
      const result = prepareEnergyAnalytics({ raw: fresh ? report.raw : null, state: current ? latest.state.core : null },
        { sharedStateEnabled: true, nowMs: at })
      const deadline = Math.min(result.nextEvaluationAt, fresh ? report.until : Infinity, current ? latest.acquiredAt + 30000 : Infinity)
      return change('energy-analytics', { ...result, validUntil: new Date(deadline).toISOString() })
    } catch { return change('energy-analytics', null, 'invalid-presentation') }
  }
  async function refreshReport() {
    const until = now() + 30000
    let raw = null
    try { raw = await readAnalytics() } catch { /* withdraw only the report */ }
    if (!running) return
    report = typeof raw === 'string' && Buffer.byteLength(raw) < ENERGY_ANALYTICS_MAX_BYTES ? { raw, until } : null
    snapshots.publishBatch([analyticsChange(now())])
    if (running) reportPoll = later(refreshReport, 15000)
  }
  function withdraw(reason) {
    latest = null
    snapshots.publishBatch(scopes.map(scope => scope === 'energy-analytics' ? analyticsChange(now()) : change(scope, historical(scope) ?? null, reason)))
  }
  function project(retryOnExpiry = true) {
    if (!running) return
    if (!latest) {
      if (readAnalytics) snapshots.publishBatch([analyticsChange(now())])
      return
    }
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
    // Compute once per projection. A stale or failed thermal card must never
    // own the current battery outlook, header or advice details.
    let advice
    if (projectAdvice) {
      try {
        advice = projectAdvice(latest.state, at)
        const deadline = Math.min(lease, advice.nextEvaluationAt)
        pendingViews.push(change('forecast-advice', {
          data: { sharedAdvice: advice.views, energyOutlook: advice.energyOutlook },
          provenance: { ...advice.parents, advice: advice.provenance },
          validUntil: new Date(deadline).toISOString(),
        }))
      } catch {
        advice = null
        pendingViews.push(change('forecast-advice', null, 'invalid-presentation'))
      }
    }
    for (const [scope, prepareView] of companions) {
      try {
        const value = prepared(prepareView(latest.state, { nowMs: at, dailySnapshot, advice }))
        // A current envelope can describe unavailable thermal products. Preserve
        // the last trajectory in that case, while withdrawing any live advice.
        const current = scope === 'thermal-model' && value?.data.card?.state !== 'ready' ? null : value
        const retained = current ?? historical(scope) ?? value
        const reason = Date.parse(retained?.provenance.sourceValidUntil) <= at ? 'source-expired' : 'source-unavailable'
        pendingViews.push(change(scope, retained, reason))
      } catch {
        pendingViews.push(change(scope, historical(scope) ?? null, 'invalid-presentation'))
      }
    }
    if (readAnalytics) pendingViews.push(analyticsChange(at))
    // A clock boundary can pass while preparing or serializing the group.
    // Re-evaluate once from the same acquisition at the current server clock.
    if (snapshots.publishBatch(pendingViews, { retryOnExpiry, expiredFallback }) === null) return project(false)
    lastWeather?.remember(pendingViews.filter(({ name, value }) => !currentOnly.has(name) && (hasWeather || !weatherScopes.includes(name))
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
      if (readAnalytics) void refreshReport()
      stopChanges = reader.onChange?.(onChange)
      if (!lastWeather) return refresh()
      startup = lastWeather.load().then(() => {
        if (!running) return
        if (scopes.some(scope => historical(scope))) withdraw('source-unavailable')
        return refresh()
      }).finally(() => { startup = null })
      return startup
    },
    refresh,
    close() {
      running = false
      cancel(reportPoll); reportPoll = null; report = null
      stopChanges?.(); stopChanges = null
      stopExpiryRefresh?.(); stopExpiryRefresh = null
      cancel(poll); poll = null; latest = null
    },
  }
}
