import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { readWeatherSupplement } from '../../lib/household/observationServer.js'
import { parseWeatherSensitivity } from '../../lib/weather/sensitivity.js'
const names = { central: 'Central', reduced_solar: 'Half solar', warm_high_gain: 'Warmer (+3°C), 1.2× solar' }
const format = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
const reading = (value, unit, places = 1) => value === null ? '—' : `${value.toFixed(places)}${unit}`
export function createWeatherSensitivityReader({ path = resolve(homedir(), '.local/state/earthship-weather/shadow/google-local-v2/scenario-advisory.json'), now = Date.now, read = readWeatherSupplement } = {}) {
  return { read: () => read({ kind: 'sensitivity', path, nowMs: now() }) }
}
export function prepareWeatherSensitivity(raw, { nowMs = Date.now() } = {}) {
  const view = parseWeatherSensitivity(raw, { nowMs })
  if (view.state !== 'ready') return null
  const maxHour = view.cases[0].trajectory.length, hours = {}
  // Preselect the bounded display for every possible slider value, including
  // the initial 24-hour selection when a shorter source horizon is selected.
  for (let hour = 1; hour <= 24; hour++) {
    const selectedHour = Math.min(hour, maxHour)
    hours[hour] = { hour: selectedHour, captionLabel: `${view.version === 2 ? 'Selected PV potential' : 'PV before electrical correction'}; temperatures at forecast hour ${selectedHour}`, rows: view.cases.map(row => {
      const point = row.trajectory[Math.min(hour, row.trajectory.length) - 1]
      return { name: names[row.name], pvLabel: reading(view.version === 2 ? row.potential_pv_kwh : row.raw_potential_pv_kwh, ' kWh', 2), minimumSocLabel: reading(row.minimum_nominal_soc_pct, '%'), airLabel: reading(point.air_f, '°F'), massLabel: reading(point.north_wall_f, '°F') }
    }) }
  }
  const data = { maxHour, hours, intervalLabel: `Scenario from ${format.format(Date.parse(view.origin))} through ${format.format(Date.parse(view.through))}.`,
    scopeLabel: view.version === 2 ? 'Weather cases have no assigned probabilities. Original demand, initial state, model parameters and actions are shared across cases. Storage uses nominal capacity.' : 'Weather cases have no assigned probabilities. Load, initial state, model parameters and actions stay fixed. Storage uses nominal capacity.',
    stateLabel: `Initial SoC ${reading(view.initialSocPct, '%')} · ${reading(view.nominalBankKwh, ' kWh')} nominal bank · ${view.version === 2 ? view.domainStates.load === 'ready' ? 'learned hourly AC demand' : 'demand forecast unavailable' : `${reading(view.fixedLoadAcW, ' W', 0)} fixed AC load`}` }
  if (Buffer.byteLength(JSON.stringify(data)) > 32768) throw Error('Sensitivity presentation bound exceeded')
  return { data, validUntil: view.validUntil, nextEvaluationAt: view.nextEvaluationAt ?? Date.parse(view.validUntil), provenance: {
    reportSha256: view.reportSha256, originalReportSha256: view.originalReportSha256, modelSha256: view.modelSha256, sourceSha256: view.sourceSha256,
    origin: view.origin, through: view.through, generatedAt: view.generatedAt, validUntil: view.validUntil, probabilityClaim: false, automaticActuation: false,
    ...(view.version === 2 ? { sharedStateId: view.sharedStateId, sharedBundleId: view.sharedBundleId, inputSnapshotId: view.inputSnapshotId, confirmationId: view.confirmationId, domainStates: view.domainStates } : {}) } }
}
