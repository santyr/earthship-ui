import { createHash } from 'node:crypto'
import { shadePolicyPresentation, validateShadePolicySnapshot } from '../../lib/shades/policy.js'
import { SHADE_GROUPS } from '../../lib/shades/catalog.js'
import { SHADE_POLICY_ITEMS } from '../../lib/shades/policyModel.js'
import { outcomePresentation } from '../../lib/controls/controlState.js'
const phases = Object.fromEntries(['confirmed', 'unavailable', 'holding', 'pending', 'accepted', 'error', 'unknown'].map(phase => [phase, outcomePresentation(phase)]))
const failure = (code, status = 503) => Object.assign(Error(code), { code, status })
const contract = (snapshot, zone) => createHash('sha256').update(JSON.stringify([snapshot.sessionId, snapshot.generation, zone, snapshot.zones[zone].saved])).digest('hex')
export function prepareShadePolicy(snapshot) {
  const valid = validateShadePolicySnapshot(snapshot)
  const controls = SHADE_GROUPS.map(room => {
    const view = shadePolicyPresentation(snapshot, room.id)
    const value = view.checked === 'mixed' ? null : view.checked ? 'ON' : 'OFF'
    return { id: room.id, label: room.label, descriptionId: `control-${SHADE_POLICY_ITEMS[room.id]}-description`,
      commandContract: valid && view.canSave ? contract(snapshot, room.id) : null,
      isOn: view.checked === true, activationMode: 'hold', hint: 'Hold 600 ms', phases,
      statusText: value ?? 'Unavailable', title: view.label,
      view: { enabled: view.canSave, value, valueLabel: value ?? 'Unavailable', reason: view.label },
    }
  })
  const data = { schema: 'earthship-shade-policy-presentation/v1', controls }
  if (Buffer.byteLength(JSON.stringify(data)) > 16384) throw failure('presentation_too_large')
  return data
}
// Reuses the durable policy owner. A contract identifies the displayed preference;
// the owner rechecks session/generation and persistence before confirming a save.
// No movement, override or equipment command is introduced here.
export function createShadePolicyPresentation({ owner, now = Date.now }) {
  let pending = null, cached = null, active = 0, generation = 0, closed = false
  function invalidate() { generation++; cached = null }
  async function read() {
    if (closed) throw failure('policy_unavailable')
    const at = now()
    if (cached && at >= cached.acquiredAt && at - cached.acquiredAt < 3000) return cached
    const started = generation
    pending ??= owner.read().then(snapshot => {
      if (closed) throw failure('policy_unavailable')
      const observed = { snapshot, acquiredAt: now(), generation: started }
      if (started === generation) cached = observed
      return observed
    }).catch(error => { cached = null; throw error }).finally(() => { pending = null })
    const observed = await pending
    return observed.generation === generation ? observed : read()
  }
  const envelope = (snapshot, acquiredAt) => ({ schema: 'earthship-shade-policy-view/v1', data: prepareShadePolicy(snapshot),
    leaseMs: 5000, refreshAfterMs: 3000, validUntil: new Date(acquiredAt + 5000).toISOString(),
    provenance: { acquiredAt: new Date(acquiredAt).toISOString(), policySessionId: snapshot?.sessionId ?? null,
      policyGeneration: snapshot?.generation ?? null, sourceGeneration: snapshot?.sourceGeneration ?? null,
      automaticActuation: false, commissioned: false, globalReleased: false } })
  return {
    invalidate,
    close() { closed = true; invalidate() },
    async read() {
      const { snapshot, acquiredAt } = await read()
      const response = envelope(snapshot, acquiredAt)
      response.leaseMs = Math.max(1, 5000 - Math.max(0, now() - acquiredAt))
      return response
    },
    async interact(input) {
      if (!input || Array.isArray(input) || Object.keys(input).sort().join(',') !== 'contract,zone'
        || !Object.hasOwn(SHADE_POLICY_ITEMS, input.zone) || !/^[0-9a-f]{64}$/.test(input.contract ?? '')) throw failure('invalid_interaction', 400)
      if (closed) throw failure('policy_unavailable')
      if (active) throw failure('policy_busy', 409)
      active++
      try {
        const before = await owner.read()
        if (closed) throw failure('policy_unavailable')
        if (!validateShadePolicySnapshot(before) || !shadePolicyPresentation(before, input.zone).canSave) throw failure('policy_unavailable')
        if (contract(before, input.zone) !== input.contract) throw failure('policy_conflict', 409)
        const enabled = before.zones[input.zone].saved !== 'ON'
        const after = await owner.update({ zone: input.zone, enabled, expectedSessionId: before.sessionId, expectedGeneration: before.generation })
        if (closed) throw failure('save_unconfirmed')
        if (!validateShadePolicySnapshot(after) || !after.connected || !after.zones[input.zone].authoritative
          || after.zones[input.zone].saved !== (enabled ? 'ON' : 'OFF')) throw failure('save_unconfirmed')
        return { ...envelope(after, now()), outcome: { phase: 'confirmed', ...outcomePresentation('confirmed') } }
      } finally { active--; invalidate() }
    },
  }
}
