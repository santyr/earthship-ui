const TIME_ZONE = 'America/Denver'
const time = new Intl.DateTimeFormat('en-US', { timeZone: TIME_ZONE, hour: 'numeric', minute: '2-digit', hour12: true })
const date = new Intl.DateTimeFormat('en-US', { timeZone: TIME_ZONE, weekday: 'short', month: 'short', day: 'numeric' })
export function prepareClock(nowMs = Date.now()) {
  if (!Number.isSafeInteger(nowMs) || nowMs < 0) throw Error('Invalid household clock')
  const at = new Date(nowMs), nextEvaluationAt = (Math.floor(nowMs / 60000) + 1) * 60000
  return { data: { timeText: time.format(at), dateText: date.format(at) },
    provenance: { serverAt: at.toISOString(), timeZone: TIME_ZONE, locale: 'en-US' },
    validUntil: new Date(nextEvaluationAt).toISOString(), nextEvaluationAt }
}
// One shared timer, no source acquisition and no browser wall-clock derivation.
export function createClockProducer({ snapshots, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  let running = false, timer = null, generation
  function project() {
    if (!running) return
    cancel(timer); timer = null
    let delay = 1000
    try {
      const result = prepareClock(now())
      snapshots.publish('clock', result, generation)
      delay = Math.max(1, result.nextEvaluationAt - now())
    } catch { snapshots.unavailable('clock', 'source-unavailable', generation) }
    timer = schedule(project, delay); timer?.unref?.()
  }
  return {
    start() { if (running) return; running = true; generation = snapshots.begin('clock'); project() },
    close() { running = false; cancel(timer); timer = null },
  }
}
