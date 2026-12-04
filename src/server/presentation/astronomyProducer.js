import { advanceSourceEvidence } from '../../lib/openhab/sourceEvidence.js'
import { ASTRO_EVIDENCE_ITEMS } from '../../lib/weather/astroPresentation.js'
import { prepareAstronomy, ASTRONOMY_DISPLAY_ITEMS } from './astronomy.js'
export const ASTRONOMY_ITEMS = [...ASTRO_EVIDENCE_ITEMS, ...ASTRONOMY_DISPLAY_ITEMS]
export const ASTRONOMY_THINGS = ['astro:sun:local', 'astro:moon:local']
export function createAstronomyProducer({ reader, snapshots, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  let running = false, pending = null, poll = null, evaluation = null, held = null, generation
  const evidence = {}, scope = 'astronomy'
  const later = (fn, delay) => { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  function withdraw() { held = null; cancel(evaluation); evaluation = null; snapshots.unavailable(scope, 'source-unavailable', generation) }
  function project() {
    cancel(evaluation); evaluation = null
    if (!running || !held) return
    try {
      const at = now(), lease = held.acquiredAt + 30000
      if (at >= lease) { withdraw(); return }
      const result = prepareAstronomy({ ...held, evidence, connected: true }, { nowMs: at })
      const deadline = Math.min(lease, result.nextEvaluationAt)
      snapshots.publish(scope, { data: result.data, provenance: result.provenance, validUntil: new Date(deadline).toISOString() }, generation)
      evaluation = later(project, Math.max(1, deadline - now()))
    } catch { withdraw() }
  }
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    cancel(poll); poll = null; generation = snapshots.begin(scope)
    pending = Promise.resolve().then(async () => {
      try {
        const states = {}, clocks = [], things = {}, metadata = {}
        for (const name of [...ASTRONOMY_ITEMS, ...ASTRONOMY_THINGS.map(uid => 'thing:' + uid)]) {
          if (!running) return
          let result
          try { result = await reader.read(name) } catch { /* Independent failures withdraw their own evidence. */ }
          if (!running) return
          if (!result || !Number.isFinite(result.acquiredAt) || result.acquiredAt > now() || result.acquiredAt + 30000 <= now()) result = null
          if (result) clocks.push(result.acquiredAt)
          if (name.startsWith('thing:')) things[name.slice(6)] = result?.status === 'ONLINE'
          else if (ASTRONOMY_DISPLAY_ITEMS.includes(name)) {
            states[name] = typeof result?.state === 'string' && result.state.length <= 128 ? result.state : 'NULL'
            metadata[name] = { acquiredAt: result?.acquiredAt ?? null, lastStateUpdate: result?.lastStateUpdate ?? null }
          }
          else {
            const state = typeof result?.state === 'string' && result.state.length <= 128 ? result.state : undefined
            evidence[name] = advanceSourceEvidence(evidence[name], result?.lastStateUpdate, state, now()).evidence
            states[name] = evidence[name].state
          }
        }
        if (!clocks.length) { withdraw(); return }
        held = { states, metadata, acquiredAt: Math.min(...clocks), sunOnline: things['astro:sun:local'], moonOnline: things['astro:moon:local'] }; project()
      } finally { pending = null; if (running) poll = later(() => { poll = null; void refresh() }, 15000) }
    })
    return pending
  }
  return { start() { if (running) return pending ?? Promise.resolve(); running = true; return refresh() }, refresh,
    close() { running = false; cancel(poll); cancel(evaluation); poll = evaluation = null; held = null; for (const name of Object.keys(evidence)) delete evidence[name] } }
}
