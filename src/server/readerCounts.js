// A request can show that a compatibility route is still targeted. It cannot
// identify a client behind a proxy or prove the client consumed the response.
const routes = new Map([
  ['/api/household-battery-performance', 'batteryPerformance'],
  ['/api/household-captured-pv-performance', 'capturedPvPerformance'],
  ['/api/household-chronological-summary', 'chronological'],
  ['/api/weather-capabilities', 'weatherCapabilities'],
  ['/api/weather-marginals', 'weatherMarginals'],
  ['/api/weather-rain-shadow', 'weatherRainShadow'],
  ['/api/weather-sensitivity', 'weatherSensitivity'],
  ['/api/household-state', 'state'],
  ['/api/household-observation', 'observation'],
  ['/api/household-energy-observation', 'energy'],
  ['/api/household-profiled-energy-observation', 'profiled'],
  ['/api/household-calibrated-energy-observation', 'calibrated'],
  ['/api/household-energy-performance', 'energyPerformance'],
  ['/api/household-profiled-energy-performance', 'profiledPerformance'],
  ['/api/household-calibrated-energy-performance', 'calibratedPerformance'],
  ['/api/daily-pv-potential', 'dailyPv'],
  ['/api/daily-pv-performance', 'dailyPvPerformance'],
  ['/api/terrain-daylight', 'terrain'],
  ['/api/weather-production', 'weather'],
  ['/api/household-advice', 'advice'],
  ['/api/household-advice-presentation', 'advicePresentation'],
  ['/api/household-advice-events', 'adviceEvents'],
  ['/api/household-advice-feedback', 'adviceFeedback'],
  ['/api/household-advice-state', 'adviceState'],
  ['/api/household-advice-context', 'adviceContext'],
  ['/api/household-shade-observations', 'shadeObservations'],
])

function peer(address) {
  if (!address) return 'unknown'
  return address === '::1' || /^(?:::ffff:)?127\./.test(address) ? 'loopback' : 'other'
}

export function createReaderCounts({
  emit = event => console.log(JSON.stringify(event)),
  schedule = setTimeout, cancel = clearTimeout, now = () => performance.now(),
} = {}) {
  const started = now()
  const totals = Object.fromEntries([...routes.values(), 'presentation'].map(key =>
    [key, { loopback: 0, other: 0, unknown: 0 }]))
  let closed = false
  let timer
  function observe(req) {
    if (closed || req.method !== 'GET') return
    let path
    try { path = new URL(req.url, 'http://localhost').pathname } catch { return }
    const key = path.startsWith('/api/presentation/v1/') ? 'presentation' : routes.get(path)
    if (!key) return
    const source = peer(req.socket?.remoteAddress)
    const row = totals[key]
    if (row[source] < Number.MAX_SAFE_INTEGER) row[source]++
  }
  function report() {
    try {
      emit({ event: 'earthship_reader_counts_v3', elapsedMs: Math.floor(now() - started),
        final: closed, totals: structuredClone(totals) })
    } catch { /* Diagnostics must not interrupt serving or shutdown. */ }
  }
  function arm(delay) {
    timer = schedule(() => {
      if (closed) return
      report()
      if (!closed) arm(3600000)
    }, delay)
    timer.unref()
  }
  arm(60000)
  return { observe, close() {
    if (closed) return
    closed = true
    cancel(timer)
    report()
  } }
}
