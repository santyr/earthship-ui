import { prepareLegacyAdvice } from './legacyAdvice.js'
// One bounded private-file acquisition and projection shared by all clients.
// Failures may retain historical report bytes, but always withdraw current advice.
export function createLegacyAdviceOwner({ readInput, now = Date.now }) {
  let closed = false, pending = null, cached = null, lastGood = null, revision = 0, version = 0, projection = null
  function invalidate() { version++; cached = null; projection = null }
  function read() {
    if (closed) return Promise.reject(Error('Advice owner closed'))
    if (pending) return pending
    if (cached && now() < cached.until) return Promise.resolve(cached)
    const started = now(), generation = version
    pending = Promise.resolve().then(readInput).then(input => {
      if (closed || generation !== version) throw Error('Advice source changed during acquisition')
      if (now() >= started + 15000) throw Error('Advice acquisition expired')
      // Validate the complete input before retaining any successful snapshot.
      prepareLegacyAdvice(input, { nowMs: now() })
      lastGood = { input: structuredClone(input), acquiredAt: started }
      return { input, acquiredAt: started, lastSuccessfulAt: started, lastAttemptAt: started, refreshFailed: false }
    }).catch(error => {
      if (closed || generation !== version) throw error
      return { input: lastGood?.input ?? { raw: null }, acquiredAt: started, lastSuccessfulAt: lastGood?.acquiredAt ?? null, lastAttemptAt: started, refreshFailed: true }
    }).then(result => {
      if (closed || generation !== version || now() >= started + 15000) throw Error('Advice acquisition expired')
      cached = { ...result, revision: ++revision, until: Math.min(started + 15000, now() + 1000) }; projection = null
      return cached
    }).finally(() => { pending = null })
    return pending
  }
  return {
    async presentation() {
      const source = await read(), at = now()
      if (closed || cached !== source || at >= source.acquiredAt + 15000) throw Error('Advice source unavailable')
      if (!projection || projection.revision !== source.revision || at >= projection.until) {
        const result = prepareLegacyAdvice({ ...source.input, refreshFailed: source.refreshFailed }, { nowMs: at })
        projection = { revision: source.revision, result, until: Math.min(result.nextEvaluationAt, source.acquiredAt + 15000) }
      }
      const leaseMs = Math.min(5000, projection.until - now())
      if (leaseMs < 1) throw Error('Advice projection expired')
      const view = { schema: 'earthship-legacy-advice-view/v1', ...structuredClone(projection.result),
        provenance: { ...structuredClone(projection.result.provenance), lastSuccessfulAt: source.lastSuccessfulAt, lastAttemptAt: source.lastAttemptAt },
        leaseMs, refreshAfterMs: Math.min(3000, leaseMs) }
      if (Buffer.byteLength(JSON.stringify(view)) > 69632) throw Error('Advice response exceeds bound')
      return view
    },
    async source() {
      const result = await read()
      if (closed || cached !== result || result.refreshFailed || now() >= result.acquiredAt + 15000) throw Error('Advice source unavailable')
      return structuredClone(result.input)
    },
    invalidate,
    close() { closed = true; invalidate(); lastGood = null },
    get statistics() { return { pending: Boolean(pending), cached: Boolean(cached), retainedReport: Boolean(lastGood), closed } },
  }
}
