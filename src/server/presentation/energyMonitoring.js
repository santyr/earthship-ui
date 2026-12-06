import { createHash } from 'node:crypto'
import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { readObservation } from '../../lib/household/observationServer.js'
import { parseEnergyObservation, parseEnergyPerformance } from '../../lib/household/energyObservation.js'
const formatter = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
const date = value => formatter.format(Date.parse(value))
const kwh = value => value == null ? 'Unavailable' : `${Math.max(0, value).toFixed(2)} kWh`
const soc = value => value == null ? 'Unavailable' : `${value.toFixed(1)}%`
export function createEnergyMonitoringReader({ energyReader, performancePath = resolve(homedir(), '.local/state/household-intel/energy-performance.json'), read = readObservation, now = Date.now }) {
  return { async read() {
    let energy = null, performance = null
    try { energy = await energyReader.read() } catch {}
    try { performance = await read(performancePath, now(), parseEnergyPerformance, 32768) } catch {}
    return { energy, performance }
  } }
}
export function prepareEnergyMonitoring(input, { nowMs = Date.now() } = {}) {
  const energy = parseEnergyObservation(input?.energy, { nowMs }), performance = parseEnergyPerformance(input?.performance, { nowMs })
  const sameModel = !energy?.cohort_id || energy.cohort_id === performance?.cohort_id
  let deadline = nowMs + 30000
  for (const source of [energy, performance]) { const time = Date.parse(source?.valid_until); if (time > nowMs) deadline = Math.min(deadline, time) }
  let forecast = null
  if (energy?.status === 'available') {
    const maxPv = Math.max(0.1, ...energy.trajectory.map(row => row.potential_pv_kwh))
    const hours = {}, bars = energy.trajectory.map((row, i) => {
      hours[i + 1] = `Hour ${i + 1} · ending ${date(row.at)}: ${kwh(row.potential_pv_kwh)} potential, ${kwh(row.captured_pv_kwh)} modeled capture, ${soc(row.nominal_soc_pct)} nominal SoC.`
      return { x: 44 + i * 26, y: 180 - row.potential_pv_kwh / maxPv * 150, height: row.potential_pv_kwh / maxPv * 150,
        title: `${date(row.at)}: ${kwh(row.potential_pv_kwh)} potential PV; ${soc(row.nominal_soc_pct)} nominal SoC` }
    })
    forecast = { expired: energy.expired, potentialLabel: kwh(energy.potential_pv_24h_kwh), captureLabel: kwh(energy.captured_pv_24h_kwh), finalSocLabel: soc(energy.trajectory.at(-1)?.nominal_soc_pct),
      maxPvLabel: maxPv.toFixed(1), bars, hours, socLine: energy.storage_status !== 'conditional' ? '' : energy.trajectory.map((row, i) => `${42 + (i + 0.5) * 26},${180 - row.nominal_soc_pct * 1.5}`).join(' '),
      issueLabel: date(energy.issued_at), endLabel: date(energy.trajectory.at(-1).at),
      assumptionLabel: energy.storage_status === 'conditional' ? `Assumes ${energy.household_ac_load_w_assumption.toFixed(0)} W household load stays constant, from ${soc(energy.initial_soc_pct)} SoC.` : 'Storage forecast unavailable; current load or battery evidence is missing.' }
  }
  const accuracy = performance && sameModel ? { expired: performance.expired, rows: ['1', '6', '12', '24'].map(hour => {
    const row = performance.by_horizon[hour]
    return { hourLabel: `${hour}h`, values: ['pv_load_scenario', 'constant_power', 'hold_soc'].map(model => row.count ? row.mae_soc_pct[model].toFixed(2) : 'Collecting'), samplesLabel: `${row.count} / ${row.attempted_count}`, days: row.unique_origin_days }
  }), lastTargetLabel: performance.last_target_at ? date(performance.last_target_at) : 'Collecting', updatedLabel: date(performance.generated_at) } : null
  const data = { forecast, accuracy, accuracyUnavailableLabel: performance ? 'Collecting comparisons for this model' : 'Scenario accuracy report unavailable' }
  if (Buffer.byteLength(JSON.stringify(data)) > 32768) throw Error('Energy monitoring presentation bound exceeded')
  const provenance = { automaticActuation: false }
  for (const [key, report] of [['energy', energy], ['performance', performance]]) provenance[key] = report ? { reportSha256: createHash('sha256').update(input[key]).digest('hex'), cohortId: report.cohort_id, issuedAt: report.issued_at ?? null, generatedAt: report.generated_at, validUntil: report.valid_until } : null
  return { data, provenance, validUntil: new Date(deadline).toISOString(), nextEvaluationAt: deadline }
}
