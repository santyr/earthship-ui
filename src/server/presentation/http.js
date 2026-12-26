// Fixed scopes are registered by server producers, never allocated from arbitrary
// client input. Every SSE connection begins with the current full snapshot;
// reconnect never depends on an unbounded replay log.
export function createPresentationHttp({ snapshots, scopes, sources = new Map(), maxStreams = 64, maxBufferedBytes = 262144, heartbeatMs = 15000 }) {
  // Registry entries are fixed at startup. Keep room for derived scopes without
  // increasing the per-client selection, payload, stream or queue limits.
  if (!Array.isArray(scopes) || scopes.length > 96 || new Set(scopes).size !== scopes.length || scopes.some(name => !/^[a-z][a-z0-9-]{0,63}$/.test(name))) throw Error('Invalid presentation scopes')
  if (!Number.isInteger(maxStreams) || maxStreams < 1 || maxStreams > 64 || !Number.isInteger(maxBufferedBytes) || maxBufferedBytes < 1024 || maxBufferedBytes > 1048576 || !Number.isInteger(heartbeatMs) || heartbeatMs < 100 || heartbeatMs > 30000) throw Error('Invalid presentation transport limits')
  const allowed = new Set(scopes), streams = new Set()
  if (!(sources instanceof Map) || sources.size > scopes.length || [...sources].some(([scope, source]) => !allowed.has(scope)
    || typeof source?.read !== 'function' || typeof source?.subscribe !== 'function')) throw Error('Invalid presentation sources')
  // Trusted server-owned scopes can share transport without sharing acquisition,
  // expiry or equipment authority. Copy the registry; clients cannot extend it.
  const selectedSources = new Map(sources)
  const sourceFor = scope => selectedSources.get(scope) ?? snapshots
  // Keep the internal model available to server subscribers. Share one
  // serialized display snapshot across all browser transports per revision.
  const sharedWire = new Map()
  const compactScopes = new Set(['forecast-daily', 'forecast-hourly', 'shared-weather', 'energy-forecast', 'storage-forecast', 'thermal-model', 'shared-temperature-difference', 'shared-earthship-observations', 'shared-weather-extrema', 'shared-solar-runtime', 'shared-overview-battery', 'shared-overview-weather', 'shared-overview-solar'])
  compactScopes.add('household-advice-header')
  const headerScopes = new Set(['connection-status', 'telemetry-alerts'])
  const acquisitionFields = new Map([['controls', 'acquisition'], ['shade-policy', 'acquiredAt']])
  const compactWires = new Map()
  function compactFrame(scope, wire) {
    const previous = compactWires.get(scope)
    if (previous?.wire === wire) return previous
    const { schema, scope: name, epoch, revision, publishedAt, validUntil, status, reason, data, provenance } = JSON.parse(wire)
    const acquisitionField = acquisitionFields.get(scope)
    const headerMetadata = headerScopes.has(scope)
    const carriesProvenance = headerMetadata || acquisitionField !== undefined
    let stableProvenance = headerMetadata ? null : provenance
    if (acquisitionField && provenance) {
      stableProvenance = { ...provenance }
      delete stableProvenance[acquisitionField]
    }
    const content = status === 'available' ? JSON.stringify({ status, reason, data, provenance: stableProvenance }) : null
    let lease = null
    const validProvenance = !carriesProvenance || provenance && typeof provenance === 'object' && !Array.isArray(provenance)
    if (validProvenance && content !== null && previous?.content === content && previous.epoch === epoch && previous.revision + 1 === revision) {
      const renewal = JSON.stringify({ schema, scope: name, epoch, revision, publishedAt, validUntil, ...(carriesProvenance ? { provenance } : {}) })
      if (Buffer.byteLength(renewal) <= (carriesProvenance ? 2048 : 1024)) lease = renewal
    }
    const previousControlWire = scope === 'controls' && previous?.epoch === epoch && previous.revision + 1 === revision
      ? previous.wire : null
    const frame = { wire, content, epoch, revision, lease, previousControlWire }
    compactWires.set(scope, frame)
    return frame
  }
  let lastSparklineFrame
  function sparklineFrame(wire) {
    const previous = lastSparklineFrame
    if (previous?.wire === wire) return previous
    const { schema, scope, epoch, revision, publishedAt, validUntil, status, reason, data, provenance } = JSON.parse(wire)
    const charts = data?.history
    let pointWire = null, tailPatch = null
    if (status === 'available' && charts && Object.keys(charts).length === 3
      && ['outdoorSpark', 'indoorSpark', 'pressureSpark'].every(key => Array.isArray(charts[key]?.points))) {
      const parts = Object.entries(charts).map(([key, { points, ...presentation }]) => ({ key, points, presentation }))
      pointWire = JSON.stringify(parts.map(({ key, points }) => [key, points]))
      if (previous?.epoch === epoch && previous.revision + 1 === revision && previous.pointWire === pointWire && previous.reason === reason) {
        const history = Object.fromEntries(parts.map(({ key, presentation }) => [key, presentation]))
        const patch = JSON.stringify({ schema, scope, epoch, revision, publishedAt, validUntil, provenance, history })
        if (Buffer.byteLength(patch) <= 16384 && Buffer.byteLength(patch) + '-sparkline-tail'.length < Buffer.byteLength(wire)) tailPatch = patch
      }
    }
    lastSparklineFrame = { wire, epoch, revision, reason, pointWire, tailPatch }
    return lastSparklineFrame
  }
  function publicWire(scope, wire, compactControls = false, compactShadePolicy = false) {
    const compactPhases = scope === 'controls' && compactControls || scope === 'shade-policy' && compactShadePolicy
    if (scope !== 'station-status' && scope !== 'home-live' && scope !== 'bitcoin-card' && !compactPhases) return wire
    const cached = sharedWire.get(scope)
    if (cached?.wire === wire) return cached.output
    const envelope = JSON.parse(wire)
    if (scope === 'station-status' && envelope.data) delete envelope.data.station
    if (scope === 'bitcoin-card' && envelope.data) delete envelope.data.overviewBitcoin
    if (scope === 'home-live') {
      if (envelope.data) delete envelope.data.overviewWeather
      if (envelope.provenance) delete envelope.provenance.overviewWeather
      if (envelope.data) delete envelope.data.overviewSolar
      if (envelope.provenance) delete envelope.provenance.overviewSolar
      if (envelope.data) delete envelope.data.overviewFountain
      if (envelope.provenance) delete envelope.provenance.overviewFountain
      if (envelope.data?.overviewBattery) delete envelope.data.overviewBattery.dc
      if (envelope.provenance?.overviewBattery) delete envelope.provenance.overviewBattery.dc
    }
    if (compactPhases) {
      const rows = envelope.data?.controls
      const phases = Array.isArray(rows) ? rows[0]?.phases : undefined
      const encoded = JSON.stringify(phases)
      if (encoded && envelope.data.phases === undefined && rows.every(row => JSON.stringify(row.phases) === encoded)) {
        envelope.data.phases = phases
        for (const row of rows) delete row.phases
      }
    }
    const output = JSON.stringify(envelope)
    sharedWire.set(scope, { wire, output })
    return output
  }
  function controlPatch(frame) {
    if (frame.patch !== undefined) return frame.patch
    frame.patch = null
    if (!frame.previousControlWire) return null
    const before = JSON.parse(publicWire('controls', frame.previousControlWire, true))
    frame.previousControlWire = null
    const current = publicWire('controls', frame.wire, true)
    const { schema, scope, epoch, revision, publishedAt, validUntil, status, reason, data, provenance } = JSON.parse(current)
    if (before.status !== 'available' || status !== 'available' || reason !== before.reason || !before.data || !data) return null
    const { controls: previousRows, ...previousData } = before.data
    const { controls: rows, ...currentData } = data
    if (!Array.isArray(rows) || !Array.isArray(previousRows) || rows.length !== previousRows.length
      || rows.length > 16 || JSON.stringify(previousData) !== JSON.stringify(currentData)
      || provenance === null || typeof provenance !== 'object' || Array.isArray(provenance)
      || new Set(rows.map(row => row?.id)).size !== rows.length
      || rows.some((row, index) => typeof row?.id !== 'string' || row.id !== previousRows[index]?.id)) return null
    const changed = rows.filter((row, index) => JSON.stringify(row) !== JSON.stringify(previousRows[index]))
    if (!changed.length || changed.length === rows.length) return null
    const patch = JSON.stringify({ schema, scope, epoch, revision, publishedAt, validUntil, provenance, controls: changed })
    const bytes = Buffer.byteLength(patch)
    if (bytes <= 16384 && bytes + '-control-patch'.length < Buffer.byteLength(current)) frame.patch = patch
    return frame.patch
  }
  let heartbeat = null, closed = false
  function maintainHeartbeat() {
    if (!streams.size) { clearInterval(heartbeat); heartbeat = null; return }
    if (heartbeat) return
    heartbeat = setInterval(() => { for (const stream of streams) stream.send('event: heartbeat\ndata: {}\n\n') }, heartbeatMs)
    heartbeat.unref?.()
  }
  function middleware(req, res, next) {
    const path = (req.url || '').split('?')[0]
    if (!path.startsWith('/api/presentation/')) return next()
    const match = /^\/api\/presentation\/v1\/([a-z][a-z0-9-]{0,63})(\/events)?$/.exec(path)
    const multiplex = path === '/api/presentation/v1/events'
    if (!multiplex && (!match || !allowed.has(match[1]))) { res.statusCode = 404; res.end(); return }
    if (req.method !== 'GET') { res.statusCode = 405; res.setHeader('Allow', 'GET'); res.end(); return }
    if (closed) { res.statusCode = 503; res.end(); return }
    let selected, compact = false, compactControls = false, compactAcquisition = false, compactHeader = false, compactRows = false, compactSparks = false, compactShadePolicy = false, batch = false
    if (multiplex) {
      try {
        if (req.url.length > 4096) throw Error('Scope request bound')
        const query = new URL(req.url, 'http://household.invalid').searchParams
        selected = query.get('scopes')?.split(',')
        compactShadePolicy = query.get('compact') === '7'
        compactSparks = compactShadePolicy || query.get('compact') === '6'
        compactRows = compactSparks || query.get('compact') === '5'
        compactHeader = compactRows || query.get('compact') === '4'
        compactAcquisition = compactHeader || query.get('compact') === '3'
        compactControls = compactAcquisition || query.get('compact') === '2'
        compact = compactControls || query.get('compact') === '1'
        batch = query.get('batch') === '1' && compactAcquisition && selected?.length > 1 && selected.includes('controls')
        if ([...query.keys()].length !== 1 + Number(compact) + Number(batch) || query.getAll('scopes').length !== 1 || !selected?.length || selected.length > 32
          || new Set(selected).size !== selected.length || selected.some(scope => !allowed.has(scope))) throw Error('Invalid selected scopes')
      } catch { res.statusCode = 400; res.end(); return }
    } else {
      selected = [match[1]]
      compactShadePolicy = Boolean(match[2] && req.url.endsWith('/events?compact=7'))
      compactSparks = compactShadePolicy || Boolean(match[2] && req.url.endsWith('/events?compact=6'))
      compactRows = compactSparks || Boolean(match[2] && req.url.endsWith('/events?compact=5'))
      compactHeader = compactRows || Boolean(match[2] && req.url.endsWith('/events?compact=4'))
      compactAcquisition = compactHeader || match[2] && req.url.endsWith('/events?compact=3')
      compactControls = compactAcquisition || match[2] && req.url.endsWith('/events?compact=2')
      compact = compactControls || match[2] && req.url.endsWith('/events?compact=1')
    }
    if (!multiplex && !match[2]) {
      const scope = selected[0]
      try { const wire = sourceFor(scope).read(scope); res.setHeader('Content-Type', 'application/json; charset=utf-8'); res.setHeader('Cache-Control', 'no-store'); res.end(publicWire(scope, wire)) }
      catch { res.statusCode = 503; res.end() }
      return
    }
    if (streams.size >= maxStreams) { res.statusCode = 503; res.setHeader('Retry-After', '5'); res.end(); return }
    const subscriptions = []
    // Hold at most one existing wire reference per scope until all
    // subscriptions succeed. A refused admission must send no SSE frames.
    let pendingReplay = new Map()
    let initial = batch ? [] : null, initialBytes = 2
    let ended = false
    const stream = {
      send(text) {
        if (ended) return
        if (res.destroyed || res.writableLength + Buffer.byteLength(text) > maxBufferedBytes) { cleanup(); res.destroy(); return }
        res.write(text)
      },
      close() { cleanup(); res.destroy() },
    }
    function cleanup() {
      if (ended) return
      ended = true; pendingReplay = null; initial = null; for (const unsubscribe of subscriptions) unsubscribe(); subscriptions.length = 0; streams.delete(stream)
      res.off('close', cleanup); res.off('error', cleanup); maintainHeartbeat()
    }
    function flushInitial(complete) {
      const frames = initial
      initial = null
      if (complete && frames.length === selected.length) {
        stream.send(`event: presentation-batch\ndata: [${frames.map(frame => frame.wire).join(',')}]\n\n`)
      } else {
        for (const { id, wire } of frames) stream.send(`id: ${id}\nevent: presentation\ndata: ${wire}\n\n`)
      }
    }
    streams.add(stream); res.once('close', cleanup); res.once('error', cleanup)
    try {
      for (const scope of selected) {
        if (ended) break
        let sent = null
        const deliver = wire => {
          if (!res.headersSent) {
            res.setHeader('Content-Type', 'text/event-stream; charset=utf-8')
            res.setHeader('Cache-Control', 'no-store')
            res.setHeader('X-Accel-Buffering', 'no')
          }
          const useHeader = compactHeader && headerScopes.has(scope)
          const useSparks = compactSparks && scope === 'home-sparklines'
          const useCompact = compact && (compactScopes.has(scope) || compactAcquisition && acquisitionFields.has(scope) || useHeader || useSparks)
          const envelope = useSparks ? sparklineFrame(wire)
            : compactScopes.has(scope) || acquisitionFields.has(scope) || useHeader ? compactFrame(scope, wire) : JSON.parse(wire)
          const id = multiplex ? `${envelope.epoch}:${scope}:${envelope.revision}` : `${envelope.epoch}:${envelope.revision}`
          const continuous = useCompact && sent?.epoch === envelope.epoch && sent.revision + 1 === envelope.revision
          const lease = continuous && envelope.lease
          const patch = continuous && !lease && scope === 'controls' && compactRows && controlPatch(envelope)
          const sparklineTail = continuous && useSparks && envelope.tailPatch
          if (lease) {
            if (initial) flushInitial(false)
            stream.send(`id: ${id}\nevent: presentation-lease\ndata: ${lease}\n\n`)
          } else if (patch) {
            if (initial) flushInitial(false)
            stream.send(`id: ${id}\nevent: presentation-control-patch\ndata: ${patch}\n\n`)
          } else if (sparklineTail) {
            if (initial) flushInitial(false)
            stream.send(`id: ${id}\nevent: presentation-sparkline-tail\ndata: ${sparklineTail}\n\n`)
          } else {
            const output = publicWire(scope, wire, compactControls, compactShadePolicy)
            if (initial) {
              const bytes = Buffer.byteLength(output) + Number(initial.length > 0)
              if (initial.some(frame => frame.scope === scope) || initialBytes + bytes > Math.min(131072, maxBufferedBytes - 48)) flushInitial(false)
              else { initial.push({ id, scope, wire: output }); initialBytes += bytes }
            }
            if (!initial) stream.send(`id: ${id}\nevent: presentation\ndata: ${output}\n\n`)
          }
          if (useCompact) sent = { epoch: envelope.epoch, revision: envelope.revision }
        }
        const unsubscribe = sourceFor(scope).subscribe(scope, wire => {
          if (pendingReplay) pendingReplay.set(scope, { wire, deliver })
          else deliver(wire)
        })
        if (ended) unsubscribe(); else subscriptions.push(unsubscribe)
      }
      if (ended) return
      const replay = pendingReplay
      pendingReplay = null
      for (const { wire, deliver } of replay.values()) {
        if (ended) break
        deliver(wire)
      }
      if (initial) flushInitial(true)
      maintainHeartbeat()
    } catch {
      cleanup()
      if (!res.headersSent) {
        res.statusCode = 503; res.setHeader('Retry-After', '5'); res.end()
      } else res.destroy()
    }
  }
  return { middleware, close() { closed = true; for (const stream of [...streams]) stream.close(); maintainHeartbeat() }, get statistics() { return { streams: streams.size, heartbeatActive: heartbeat !== null } } }
}
