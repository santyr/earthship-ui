import { createPresentationSnapshots } from './snapshots.js'

// One bounded acquisition and polling loop for a prepared scope of any
// number of visible subscribers. The upstream owner retains its own custody.
export function createDemandPresentationSource({ scope, read, pollMs, maxBytes, now = Date.now,
  schedule = setTimeout, cancel = clearTimeout }) {
  if (!Number.isInteger(pollMs) || pollMs < 1000 || pollMs > 15000) throw Error('Invalid demand polling interval')
  const snapshots = createPresentationSnapshots({ now, schedule, cancel, maxScopes: 1, maxBytes })
  let watchers = 0, poll = null, pending = false, generation = 0, closed = false

  function stopPoll() { cancel(poll); poll = null }
  async function acquire() {
    if (closed || !watchers || pending) return
    stopPoll(); pending = true
    const started = generation
    const accepts = () => !closed && watchers && started === generation
    try {
      const value = await read()
      if (accepts()) snapshots.publish(scope, value)
    } catch {
      if (accepts()) snapshots.unavailable(scope)
    } finally {
      pending = false
      if (!closed && watchers) {
        poll = schedule(() => { poll = null; void acquire() }, started === generation ? pollMs : 0)
        poll?.unref?.()
      }
    }
  }
  return {
    read(name) {
      if (name !== scope) throw Error('Unknown demand presentation scope')
      return snapshots.read(scope)
    },
    subscribe(name, listener) {
      if (name !== scope) throw Error('Unknown demand presentation scope')
      const stop = snapshots.subscribe(scope, listener)
      if (++watchers === 1) void acquire()
      let watching = true
      return () => {
        if (!watching || closed) return
        watching = false; stop(); watchers--
        if (!watchers) { generation++; stopPoll(); snapshots.unavailable(scope) }
      }
    },
    refresh() { generation++; void acquire() },
    close() { if (closed) return; closed = true; watchers = 0; stopPoll(); snapshots.close() },
    get watchers() { return watchers },
  }
}
