import { createHash } from 'node:crypto'
import { CONTROL_CATALOG, activationModeFor, commandTargetFor } from '../../lib/controls/catalog.js'
import { deriveControlState, outcomePresentation, VERIFIED_CAPABILITIES, circadianHealthEvaluationAt } from '../../lib/controls/controlState.js'
import { resolveReleaseMode } from '../../lib/releaseMode.js'

export const CONTROL_ITEMS = [...new Set(Object.values(CONTROL_CATALOG).flatMap(c => [c.stateItem, c.healthItem, c.couplingItem, c.resultItem]).filter(Boolean))]
export const CONTROL_THINGS = [...new Set(Object.values(CONTROL_CATALOG).map(c => c.providerThingUid).filter(Boolean))]
const LEASE_MS = 15000
// A fixed bounded projection of the existing catalog, not equipment policy.
export function prepareControls(input, { nowMs = Date.now(), releaseMode = 'maintenance', capabilities = VERIFIED_CAPABILITIES } = {}) {
  if (!Number.isSafeInteger(nowMs) || nowMs <= 0) throw Error('Invalid control clock')
  const items = input?.items ?? {}, things = input?.things ?? {}, clocks = input?.acquisition ?? {}
  const fresh = name => Number.isFinite(clocks[name]) && clocks[name] <= nowMs && clocks[name] + LEASE_MS > nowMs
  const current = Object.fromEntries(CONTROL_ITEMS.map(name => [name, fresh(name) ? items[name] : 'NULL']))
  let ownerTransitioning = false
  try { ownerTransitioning = ['accepted', 'running'].includes(String(JSON.parse(current.NightLoadOverride_Result)?.status ?? '').toLowerCase()) } catch {}
  let deadline = nowMs + LEASE_MS
  for (const at of Object.values(clocks)) if (Number.isFinite(at) && at <= nowMs && at + LEASE_MS > nowMs) deadline = Math.min(deadline, at + LEASE_MS)
  const healthAt = circadianHealthEvaluationAt(current.LivingRoomCircadian_LastResult, nowMs)
  if (healthAt !== null) deadline = Math.min(deadline, healthAt)
  const mode = resolveReleaseMode(releaseMode)
  const controls = Object.entries(CONTROL_CATALOG).map(([id, control]) => {
    const provider = control.providerThingUid && fresh('thing:' + control.providerThingUid) ? things[control.providerThingUid] : null
    const view = deriveControlState(control, { items: current, nowMs, connection: fresh(control.stateItem) ? 'live' : 'offline', releaseMode: mode,
      capabilities, providerOnline: provider ? { [control.stateItem]: provider } : {}, ownerTransitioning })
    const statusText = view.valueLabel === 'Unavailable' ? 'Unavailable' : control.kind === 'action' ? `Actuator ${view.valueLabel}` : control.kind === 'safety-request' ? `Pump ${view.valueLabel}` : control.kind === 'policy-status' ? `Policy ${view.valueLabel}` : view.valueLabel
    const nextCommand = ['binary', 'binary-policy', 'owned-binary', 'policy-status'].includes(control.kind) && view.enabled ? view.value === 'ON' ? 'OFF' : 'ON' : null
    const contract = [control.kind, control.contextKey ?? '', commandTargetFor(control) ?? '', view.value ?? '', view.enabled ? 'enabled' : 'disabled', mode].join('|')
    const row = { id, label: control.label, kind: control.kind, view, statusText, isOn: view.value === 'ON', activationMode: activationModeFor(control),
      phases: Object.fromEntries(['confirmed','unavailable','holding','pending','accepted','error','unknown'].map(phase => [phase, outcomePresentation(phase)])),
      hint: activationModeFor(control) === 'tap' ? 'Tap to toggle' : 'Hold 600 ms',
      title: [view.reason, view.detail].filter(Boolean).join(' · '), descriptionId: `control-${control.stateItem}-description`,
      nextCommand, commandContract: createHash('sha256').update(contract).digest('hex') }
    return { ...row, displayId: createHash('sha256').update(JSON.stringify(row)).digest('hex') }
  })
  const data = { schema: 'earthship-controls-presentation/v1', controls }
  if (Buffer.byteLength(JSON.stringify(data)) > 32768) throw Error('Controls presentation bound exceeded')
  return { data, validUntil: new Date(deadline).toISOString(), nextEvaluationAt: deadline, provenance: {
    releaseMode: mode, acquisition: clocks, ownerTransitioning,
    circadianResultSha256: typeof current.LivingRoomCircadian_LastResult === 'string' ? createHash('sha256').update(current.LivingRoomCircadian_LastResult).digest('hex') : null,
    automaticActuation: false,
  } }
}

export function createControlsReader({ reader, now = Date.now }) {
  let closed = false, pending = null
  return {
    read() {
      if (closed) return Promise.reject(Error('Controls reader closed'))
      if (pending) return pending
      pending = Promise.resolve().then(async () => {
        const items = {}, things = {}, acquisition = {}
        const names = [...CONTROL_ITEMS, ...CONTROL_THINGS.map(uid => 'thing:' + uid)]
        // At most two requests, no per-client acquisition or unbounded queue.
        for (let i = 0; i < names.length; i += 2) {
          const pair = names.slice(i, i + 2)
          const results = await Promise.allSettled(pair.map(name => reader.read(name)))
          if (closed) throw Error('Controls reader closed')
          for (let j = 0; j < pair.length; j++) {
            const name = pair[j], result = results[j].status === 'fulfilled' ? results[j].value : null, at = now()
            if (!result || !Number.isFinite(result.acquiredAt) || result.acquiredAt > at || result.acquiredAt + LEASE_MS <= at) continue
            if (name.startsWith('thing:')) {
              if (typeof result.status !== 'string') continue
              things[name.slice(6)] = { status: result.status, statusDetail: result.statusDetail ?? '', description: result.description ?? '' }
            } else {
              if (typeof result.state !== 'string' || Buffer.byteLength(result.state) > (name.endsWith('_Result') ? 8192 : name === 'LivingRoomCircadian_LastResult' ? 4096 : 256)) continue
              items[name] = result.state
            }
            acquisition[name] = result.acquiredAt
          }
        }
        if (!Object.keys(acquisition).length) throw Error('Control sources unavailable')
        return { items, things, acquisition }
      }).finally(() => { pending = null })
      return pending
    },
    close() { closed = true },
  }
}
