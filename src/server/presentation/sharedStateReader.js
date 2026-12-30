import { createHash } from 'node:crypto'
import { readConfirmedDayReview } from './dayReview.js'
import { createDecisionReader } from './decisionReader.js'
import { watch as watchDirectory } from 'node:fs'
import { basename, dirname, resolve } from 'node:path'
import { homedir } from 'node:os'
import { readObservation } from '../../lib/household/observationServer.js'
import { parseHouseholdState, HOUSEHOLD_STATE_MAX_BYTES } from '../../lib/household/state.js'

// Retain only one validated immutable state and one in-flight read. Domain
// consumers still evaluate original product deadlines at their own projection
// clock; the short acquisition cache cannot extend any source validity.
export function createSharedStateReader({ path = resolve(homedir(), '.local/state/household-intel/shared-state/current.json'), now = Date.now, read = readObservation, validate = parseHouseholdState, watch = watchDirectory, cacheMs = 1000 } = {}) {
  if (!Number.isInteger(cacheMs) || cacheMs < 0 || cacheMs > 5000) throw Error('Invalid shared-state cache bound')
  const decisions = createDecisionReader({ path, now })
  const verified = new WeakMap()
  let cached = null, expires = 0, pending = null, closed = false
  let generation = 0, reading = 0, stopWatch = null, follow = null
  // Watch the parent so replacing the pointer does not strand a watch on
  // the previous inode. The ordinary poll remains authoritative on failure.
  function onChange(notify) {
    if (closed || stopWatch) throw Error('Shared-state watcher unavailable')
    let watcher
    function stop() {
      if (stopWatch !== stop) return
      stopWatch = null
      watcher.off?.('change', changed)
      watcher.off?.('error', stop)
      watcher.close()
    }
    function changed(_, name) {
      if (stopWatch !== stop || (name != null && name !== basename(path))) return
      generation++
      cached = null
      expires = 0
      notify()
    }
    try {
      watcher = watch(dirname(path), { persistent: false }, changed)
    } catch { return () => {} }
    stopWatch = stop
    watcher.on('error', stop)
    return stop
  }
  async function acquire(version) {
    try {
      const at = now()
      let state = null, wire
      await read(path, at, async (raw, options) => {
        state = await validate(raw, options)
        wire = raw
        return state
      }, HOUSEHOLD_STATE_MAX_BYTES)
      if (closed || !state) throw Error('Shared state unavailable')
      if (state.advisories) verified.set(state, createHash('sha256').update(wire).digest('hex'))
      if (generation === version) { cached = state; expires = at + cacheMs }
      return { state, wire }
    } catch (error) { cached = null; expires = 0; throw error }
    finally { pending = null }
  }
  function acquireOnce(fresh) {
    if (closed) return { result: Promise.reject(Error('Shared-state owner closed')) }
    // A different consumer may already be reading the superseded inode.
    // Share a single follow-up and never overlap file reads.
    if (pending) {
      if (reading === generation) return pending
      if (!follow) {
        const retry = () => { follow = null; return acquireOnce(true).result }
        follow = { result: pending.result.then(retry, retry) }
      }
      return follow
    }
    if (!fresh && cached && now() < expires) return { state: Promise.resolve(cached) }
    cached = null
    // Defer invocation so a synchronous injected read failure cannot leave a
    // rejected promise installed after acquire's finally cleared it.
    reading = generation
    pending = { result: Promise.resolve().then(() => acquire(reading)) }
    return pending
  }
  return {
    onChange,
    read() {
      const request = acquireOnce(false)
      return request.state ??= request.result.then(({ state }) => state)
    },
    async readDayReview() {
      if (closed) return null
      const view = await readConfirmedDayReview(path, now())
      return closed || !(view?.until > now()) ? null : view
    },
    async readComparison(state) {
      if (closed || state !== cached) return null
      const result = await decisions.read(state, verified.get(state))
      return !closed && state === cached ? result : null
    },
    // Direct GET shares only work in flight. Keep the original Python wire
    // representation for digest verification, never a reserialized JS object.
    readOriginal() {
      const request = acquireOnce(true)
      return request.original ??= request.result.then(({ wire }) => wire)
    },
    close() { closed = true; stopWatch?.(); decisions.clear(); cached = null; expires = 0 },
    get statistics() { return { cached: cached !== null, pending: pending !== null, closed } },
  }
}
