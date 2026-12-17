import { randomUUID } from 'node:crypto'
import { advanceGoatFeederTracker, createGoatFeederTracker, formatGoatFeedings } from '../../lib/ui/homeCardState.js'
export const GOAT_FEEDING_ITEMS = ['GoatFeedingsToday', 'Goat_Plugs_Outlet2_Switch']
const [COUNT, MOTOR] = GOAT_FEEDING_ITEMS
// Read-only presentation owner. Ordered events preserve short motor pulses;
// generation checks prevent a delayed reconciliation GET overwriting an event.
export function createGoatFeedingsProducer({ reader, events, snapshots, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  const epoch = randomUUID(), states = {}, acquired = {}, versions = new Map()
  let running = false, pending = null, timer = null, poll = null, stopEvents, generation, sequence = 0, cue = null, tracker = createGoatFeederTracker()
  const later = (fn, delay) => { const t = schedule(fn, delay); t?.unref?.(); return t }
  function motor(raw) {
    const next = advanceGoatFeederTracker(tracker, raw); tracker = next.tracker
    if (next.activated) cue = { id: `${epoch}:${++sequence}`, expiresAt: now() + 1800 }
  }
  function project() {
    cancel(timer); timer = null
    if (!running) return
    const at = now(), fresh = name => Number.isFinite(acquired[name]) && acquired[name] <= at && at < acquired[name] + 15000
    if (cue && cue.expiresAt <= at) cue = null
    if (!fresh(MOTOR)) { motor(null); cue = null }
    if (!fresh(COUNT) && !fresh(MOTOR)) { snapshots.unavailable('goat-feedings', 'source-unavailable', generation); return }
    const feedingText = formatGoatFeedings(fresh(COUNT) ? states[COUNT] : null)
    const deadline = Math.min(...GOAT_FEEDING_ITEMS.filter(fresh).map(name => acquired[name] + 15000), cue?.expiresAt ?? Infinity)
    snapshots.publish('goat-feedings', { data: { feedingText, accessibleLabel: `Goat feedings: ${feedingText}`, activationCue: cue?.id ?? null },
      provenance: { acquisition: { ...acquired }, clockMeaning: 'transport receipt only; motor measurement time unknown', automaticActuation: false }, validUntil: new Date(deadline).toISOString() }, generation)
    timer = later(project, Math.max(1, deadline - now()))
  }
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    cancel(poll); poll = null
    const before = new Map(versions)
    pending = Promise.allSettled(GOAT_FEEDING_ITEMS.map(name => Promise.resolve().then(() => reader.read(name)))).then(results => {
      if (!running) return
      GOAT_FEEDING_ITEMS.forEach((name, index) => {
        if (before.get(name) !== versions.get(name)) return
        const row = results[index].status === 'fulfilled' ? results[index].value : null
        const good = typeof row?.state === 'string' && row.state.length <= 128 && Number.isFinite(row.acquiredAt) && row.acquiredAt <= now() && now() < row.acquiredAt + 15000
        states[name] = good ? row.state : null; acquired[name] = good ? row.acquiredAt : null
        if (name === MOTOR) motor(states[name])
      }); project()
    }).finally(() => { pending = null; if (running) poll = later(() => { poll = null; void refresh() }, 5000) })
    return pending
  }
  return {
    start() {
      if (running) return pending ?? Promise.resolve()
      running = true; generation = snapshots.begin('goat-feedings')
      stopEvents = events.subscribe(event => {
        if (!running) return
        if (event.type === 'connected') { motor(null); cancel(poll); poll = null; void refresh() }
        else if (event.type === 'disconnected') { motor(null); cue = null; acquired[MOTOR] = null; project() }
        else if (event.type === 'state' && GOAT_FEEDING_ITEMS.includes(event.name) && typeof event.state === 'string' && event.state.length <= 128) {
          versions.set(event.name, (versions.get(event.name) ?? 0) + 1); states[event.name] = event.state; acquired[event.name] = now()
          if (event.name === MOTOR) motor(event.state)
          project()
        }
      })
      return refresh()
    }, refresh,
    close() { running = false; stopEvents?.(); cancel(timer); cancel(poll); timer = poll = null; cue = null; tracker = createGoatFeederTracker() },
  }
}
