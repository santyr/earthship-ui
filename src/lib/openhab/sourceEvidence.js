import { parseSourceTimestamp } from './timestamp.js'

// Shared source-clock acceptance policy. Reading a value again does not renew
// its observation time; conflicting equal-clock pairs remain unavailable.
export function advanceSourceEvidence(prior, rawTimestamp, state, nowMs = Date.now()) {
  const timestamp = parseSourceTimestamp(rawTimestamp, nowMs)
  if (timestamp !== null && prior?.lastKnown != null && timestamp < prior.lastKnown) return { accepted: false, evidence: prior }
  if (timestamp !== null && timestamp === prior?.lastKnown && prior?.conflicted) return { accepted: false, evidence: prior }
  if (timestamp !== null && timestamp === prior?.lastKnown && typeof state === 'string' && typeof prior.state === 'string' && state !== prior.state) {
    return { accepted: false, evidence: { ...prior, available: false, conflicted: true } }
  }
  const validPair = timestamp !== null && typeof state === 'string'
  return { accepted: true, evidence: {
    lastKnown: validPair ? timestamp : prior?.lastKnown ?? null, available: validPair,
    state: validPair ? state : prior?.state,
    ...(!validPair && prior?.conflicted ? { conflicted: true } : {}),
  } }
}
