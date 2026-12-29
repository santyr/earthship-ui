import { createHash } from 'node:crypto'
import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { readObservation } from '../../lib/household/observationServer.js'
import { parseShadeObservations } from '../../lib/household/shadeObservations.js'
const words = value => value.replaceAll('_', ' ')

export function prepareShadeObservations(raw, { nowMs = Date.now() } = {}) {
  const view = parseShadeObservations(raw, { nowMs })
  if (!view) return null
  let deadline = nowMs + 30000
  const rows = view.observations.map(row => {
    for (const value of [row.available_at, row.valid_until]) {
      const time = Date.parse(value)
      if (time > nowMs) deadline = Math.min(deadline, time)
    }
    const position = !row.current || row.position_open_pct === null || row.native_position === null
      ? 'Position unavailable or stale'
      : row.feedback_basis === 'independent_position'
        ? `${row.position_open_pct}% open`
        : `Estimated ${row.position_open_pct}% open`
    return { id: row.shade_id, title: `${row.shade_id} · ${row.zone}:`,
      description: `${position} · ${row.movement} · ${words(row.feedback_basis)} · origin ${words(row.origin)}. Native ${row.native_position ?? 'unknown'} (${row.native_convention}); epoch ${row.epoch}; acquisition clock ${words(row.time_basis)}.` }
  })
  const data = { rows }
  if (Buffer.byteLength(JSON.stringify(data)) > 32768) throw Error('Shade presentation bound exceeded')
  return { data, validUntil: new Date(deadline).toISOString(), nextEvaluationAt: deadline,
    provenance: { reportSha256: createHash('sha256').update(raw).digest('hex'), generatedAt: view.generated_at, automaticActuation: false,
      observations: view.observations.map(row => ({ shadeId: row.shade_id, observedAt: row.observed_at, receivedAt: row.received_at, availableAt: row.available_at, validUntil: row.valid_until, timeBasis: row.time_basis })) } }
}

// Same bounded, ownership-checked source as the existing observation endpoint.
// One producer owns its one pending read and retained report for all clients.
export function createShadeObservationsReader({ path = resolve(homedir(), '.local/state/household-intel/shade-observations.json'), now = Date.now, read = readObservation } = {}) {
  return { read: () => read(path, now(), parseShadeObservations, 32768) }
}
