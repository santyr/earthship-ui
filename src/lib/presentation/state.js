import { createPresentationTransport } from './transport.js'

// Svelte store contract without domain derivation. The final component disposer
// releases the shared transport, including its visibility listener.
let transport = null
let subscriptions = 0
export function presentationScope(name) {
  return { subscribe(listener) {
    transport ??= createPresentationTransport()
    let unsubscribe
    try { unsubscribe = transport.scope(name).subscribe(listener) }
    catch (error) { if (!subscriptions) { transport.close(); transport = null } throw error }
    subscriptions++
    let stopped = false
    return () => {
      if (stopped) return
      stopped = true
      // Retiring Svelte signals may outlive their DOM through the framework's
      // last delegated event. Withdraw only this consumer's prepared view so
      // those signals cannot retain the last payload after unsubscription.
      try { listener({ connection: 'closed', snapshot: null }) }
      finally {
        unsubscribe(); subscriptions--
        if (!subscriptions) { transport.close(); transport = null }
      }
    }
  } }
}

// An older server can explicitly refuse a new scope after a UI rollback.
export function presentationScopeWithLegacy(name, legacyName) {
  const primary = presentationScope(name)
  const legacy = presentationScope(legacyName)
  return {
    subscribe(listener) {
      let stopLegacy
      const stopPrimary = primary.subscribe(value => {
        if (value.connection === 'unsupported') {
          stopLegacy ??= legacy.subscribe(listener)
        } else if (!stopLegacy) listener(value)
      })
      return () => {
        stopPrimary()
        stopLegacy?.()
      }
    },
  }
}

// Select an already prepared row. The server's identity covers the full view,
// including the permission, command contract, labels and phases.
export function controlRowStore(scope, controlId) {
  return {
    subscribe(listener) {
      let initialized = false, previous = null
      return scope.subscribe(({ snapshot }) => {
        const data = snapshot?.status === 'available' ? snapshot.data : null
        const row = data?.controls?.find(control => control.id === controlId)
        const next = row ? { row, phases: data.phases ?? null } : null
        const sameRow = row?.displayId && row.displayId === previous?.row.displayId
        if (initialized && (sameRow || next === null && previous === null)) return
        initialized = true
        previous = next
        listener(next)
      })
    },
  }
}
