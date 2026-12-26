import { forecastLineage } from './forecastLineage.js'
import { createHash } from 'node:crypto'
import { nextHistoryDay } from './outdoorExtrema.js'
import { parseEnergyAnalyticsResult, ENERGY_ANALYTICS_MAX_BYTES, ENERGY_ANALYTICS_STALE_MS } from '../../lib/energy/analyticsResult.js'
import { priorEfcEstimateFor } from '../../lib/energy/priorEfcEstimate.js'
import { sharedAnalyticsForecast } from '../../lib/energy/sharedAnalyticsForecast.js'

export const ENERGY_ANALYTICS_PRESENTATION_MAX_BYTES = 32768
const metric = (value, suffix = '', digits = 1) => typeof value === 'number' && Number.isFinite(value) ? `${value.toFixed(digits)}${suffix}` : 'Unavailable'
const count = (value, suffix = '') => Number.isInteger(value) ? `${value}${suffix}` : 'Unavailable'
const yesNo = value => value === true ? 'Yes' : value === false ? 'No' : 'Unavailable'
const shortDate = value => /^\d{4}-\d{2}-\d{2}$/.test(value ?? '') ? new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).format(new Date(`${value}T12:00:00Z`)) : 'date unavailable'
const row = (label, value, className = null) => ({ label, value, className })
const section = (title, rows = [], notes = []) => ({ title, rows, notes })

// Canonical parsers remain the numerical and freshness authority. This projection
// carries only rendered fields, never the report or archived projection bytes.
export function prepareEnergyAnalytics({ raw, state = null } = {}, { nowMs = Date.now(), sharedStateEnabled = false } = {}) {
  if (!Number.isFinite(nowMs)) throw Error('Invalid analytics presentation clock')
  const result = parseEnergyAnalyticsResult(raw, nowMs)
  const forecast = sharedStateEnabled ? sharedAnalyticsForecast(state, nowMs) : result.forecast
  const data = presentEnergyAnalyticsResult(result, forecast)
  const selected = forecast?.shared
  const ids = [selected?.pv, selected?.storage, selected?.thermal].filter(Boolean).map(p => p.product_id)
  const lineage = sharedStateEnabled && selected?.bundle_id
    ? forecastLineage(state.forecast, state.forecast.products.filter(p => ids.includes(p.product_id))) : {}
  // Re-evaluate original report/product deadlines, not a fresh TTL substituted for
  // their validity. Denver calendar rollover is scheduled independently.
  let deadline = Math.min(nowMs + 30000, nextHistoryDay(nowMs))
  const consider = value => { const at = typeof value === 'number' ? value : Date.parse(value); if (at > nowMs) deadline = Math.min(deadline, at) }
  if (result.generatedAtMs !== null) consider(result.generatedAtMs + ENERGY_ANALYTICS_STALE_MS + 1)
  for (const source of [forecast, forecast?.shared, forecast?.weather, forecast?.dailyPv, forecast?.householdEnergy, forecast?.shared?.weather, forecast?.shared?.pv, forecast?.shared?.storage, forecast?.shared?.thermal, ...(sharedStateEnabled ? state?.forecast?.products ?? [] : [])]) {
    for (const key of ['validFor', 'validUntil', 'valid_until', 'available_at']) consider(source?.[key])
  }
  if (forecast && !forecast.schema && !forecast.weather) { consider(forecast.issuedAt); consider(Date.parse(forecast.issuedAt) + 6 * 3600000 + 1) }
  if (sharedStateEnabled) { consider(state?.published_at); consider(state?.forecast?.available_at) }
  if (Buffer.byteLength(JSON.stringify(data)) > ENERGY_ANALYTICS_PRESENTATION_MAX_BYTES) throw Error('Energy analytics presentation bound exceeded')
  return { data, validUntil: new Date(deadline).toISOString(), nextEvaluationAt: deadline, provenance: {
    ...lineage,
    reportSha256: typeof raw === 'string' && Buffer.byteLength(raw) < ENERGY_ANALYTICS_MAX_BYTES ? createHash('sha256').update(raw).digest('hex') : null,
    generatedAt: result.generatedAtMs === null ? null : new Date(result.generatedAtMs).toISOString(),
    sourceValidUntil: result.generatedAtMs === null ? null : new Date(result.generatedAtMs + ENERGY_ANALYTICS_STALE_MS + 1).toISOString(),
    accountingRevision: result.accounting?.latestRevision ?? null, acRevision: result.acLoad?.latest?.revision ?? null,
    stateId: forecast?.shared?.state_id ?? null, snapshotId: forecast?.shared?.snapshot_id ?? null, bundleId: forecast?.shared?.bundle_id ?? null,
    issuedAt: forecast?.shared?.issued_at ?? forecast?.issuedAt ?? null, forecastValidUntil: forecast?.shared?.valid_until ?? forecast?.validFor ?? null,
    automaticActuation: false,
  } }
}

function forecastSection(f) {
  const output = section('Forecast')
  if (f?.schema === 'earthship-shared-analytics-forecast/v1') {
    output.notes.push(`${f.status} · ${f.reason ?? 'Selected household forecast'}`)
    const s = f.shared
    if (s) {
      output.stateId = s.state_id; output.bundleId = s.bundle_id
      output.notes.push('Conditional forecast; physical calibration remains unqualified.')
      output.rows.push(row('Issued / expires', `${s.issued_at ?? 'Unavailable'} / ${s.valid_until ?? 'Unavailable'}`))
      for (const day of s.pv?.days ?? []) output.rows.push(row(`PV ${day.date} (${day.scope === 'remaining' ? 'remaining' : 'full day'})`, metric(day.potential_kwh, ' kWh')))
      if (s.storage) { if (Number.isFinite(s.storage.horizon_hours)) output.rows.push(row('Storage forecast horizon', `${s.storage.horizon_hours} hours`)); output.rows.push(row('Predicted low SoC', metric(s.storage.minimum, '%'))) }
      if (s.thermal) { if (Number.isFinite(s.thermal.horizon_hours)) output.rows.push(row('Thermal forecast horizon', `${s.thermal.horizon_hours} hours`)); output.rows.push(row(s.thermal.entity_id === 'hallway' ? 'Hallway forecast range' : 'Home forecast range', `${metric(s.thermal.minimum, '°F')} – ${metric(s.thermal.maximum, '°F')}`)) }
      output.references = [row('State', s.state_id), row('Snapshot', s.snapshot_id), row('Bundle / scenario', `${s.bundle_id ?? 'Unavailable'} / ${s.scenario_id ?? 'Unavailable'}`)]
    }
  } else if (f?.weather) {
    output.notes.push(`Forecast set: ${f.status} · ${f.reason ?? 'Current issued products'}`, 'Experimental component estimate — physical calibration unqualified', 'Potential estimate — uncalibrated')
    output.rows.push(row('Weather provider', `${f.weather.provider ?? 'Unavailable'} · ${f.weather.status}`), row('Weather issued / expires', `${f.weather.issuedAt ?? 'Unavailable'} / ${f.weather.validUntil ?? 'Unavailable'}`), row('Selected weather support', f.weather.productionStatus ?? 'Unavailable'), row('Daily PV provider', `${f.dailyPv.provider ?? 'Unavailable'} · ${f.dailyPv.status}`), row('Daily PV issued / expires', `${f.dailyPv.issuedAt ?? 'Unavailable'} / ${f.dailyPv.validUntil ?? 'Unavailable'}`), row('Component support', `${f.dailyPv.calibrationMode ?? 'Unavailable'} · ${f.dailyPv.reason ?? f.dailyPv.confidence ?? 'Unavailable'}`))
    if (f.dailyPv.status === 'current') output.rows.push(row('PV potential remaining today', metric(f.dailyPv.today?.potentialKwh, ' kWh')), row('PV potential tomorrow (full day)', metric(f.dailyPv.tomorrow?.potentialKwh, ' kWh')))
    output.rows.push(row('Household potential', `${f.householdEnergy.status} · ${f.householdEnergy.reason ?? f.householdEnergy.confidence ?? 'Unavailable'}`), row('Household issued / expires', `${f.householdEnergy.issuedAt ?? 'Unavailable'} / ${f.householdEnergy.validUntil ?? 'Unavailable'}`))
    if (f.householdEnergy.status === 'current') { output.rows.push(row('PV potential next 24 hours', metric(f.householdEnergy.potentialNext24hKwh, ' kWh'))); if (f.householdEnergy.storageStatus === 'conditional' && f.householdEnergy.capturedNext24hKwh !== null) output.rows.push(row('Modeled captured PV next 24 hours', metric(f.householdEnergy.capturedNext24hKwh, ' kWh'))) }
  } else {
    output.notes.push(`${f?.status ?? 'unavailable'} · ${f?.reason ?? 'No current forecast'}`, `Issued ${f?.issuedAt ?? 'unavailable'}`)
    if (f?.status === 'current') {
      output.rows.push(row("Today's PV forecast", metric(f.pv24hKwh, ' kWh')))
      if (f.nextMorningSocPct !== null) output.rows.push(row('Next morning SoC', metric(f.nextMorningSocPct, '%')))
      if (f.fullToday !== null) output.rows.push(row('Full today', yesNo(f.fullToday)))
      if (f.fullTomorrow !== null) output.rows.push(row('Full tomorrow', yesNo(f.fullTomorrow)))
    }
  }
  return output
}

export function presentEnergyAnalyticsResult(result, forecast = result?.forecast) {
  const available = !!result.accounting || !!(result.state && result.state !== 'unavailable')
  const badge = result.state === 'stale' ? 'STALE' : result.accounting?.daysPresent === 0 && !result.acLoad?.latest ? 'WAITING' : result.state === 'ready' ? 'CURRENT' : 'PARTIAL'
  const data = { schema: 'earthship-energy-analytics-presentation/v1', state: result.state, available, badge, valueLabel: null, throughLabel: null, headingLabel: null, sections: [], notes: [] }
  if (available) {
    const { accounting: a, acLoad: ac, battery: b, energy: e, lifecycle: l, winter: w, health: h } = result
    const prior = priorEfcEstimateFor(result)
    const through = result.throughDate ? `through ${shortDate(result.throughDate)}` : ac?.latest?.date ? `AC through ${shortDate(ac.latest.date)}` : 'No completed daily records'
    data.valueLabel = a?.daysPresent === 0 ? ac?.latest ? metric(ac.latest.observedKwh, ' kWh AC') : 'No daily data' : metric(a ? l.periodEfc : l.endingCumulativeEfc, a ? ' observed EFC' : ' EFC', 2)
    data.throughLabel = a && result.throughDate ? `since ${shortDate(a.windowStart)} · through ${shortDate(result.throughDate)}` : result.throughDate || ac?.latest?.date ? through : a ? `since ${shortDate(a.windowStart)} · awaiting daily data` : through
    data.headingLabel = `${badge} · ${through} · ${result.epochId}`
    data.sections.push(section('Battery', [row('Latest daily low', metric(b.latestMinSocPct, '%')), row('Daily SoC range (DoD)', metric(b.latestDepthOfDischargePct, ' pp'), 'metric-value'), row(a ? 'Daily observed EFC' : 'Daily estimated EFC', metric(b.latestEfc, '', 3)), row('Reached 99%', yesNo(b.latestReached99)), ...(b.daysSinceFull !== null ? [row('Days since full', count(b.daysSinceFull))] : []), ...(b.currentNoFullDays !== null ? [row('Current no-full run', count(b.currentNoFullDays, ' d'))] : [])]))
    data.sections.push(section('Energy', [row('PV', metric(e.latest?.pvKwh, ' kWh')), row(ac ? 'Observed AC load' : 'Load', a && !ac?.latest ? 'Awaiting qualified AC day' : metric(ac?.latest?.observedKwh ?? e.latest?.loadKwh, ' kWh')), row('Charge', metric(e.latest?.chargeKwh, ' kWh')), row('Discharge', metric(e.latest?.dischargeKwh, ' kWh')), ...(e.observedCurtailmentKwh !== null ? [row('Observed curtailment', metric(e.observedCurtailmentKwh, ' kWh'))] : [])]))
    data.sections.push(w.status === 'unavailable' ? section('Winter', [], ['Qualified winter analysis is pending.']) : section('Winter', [row('Observation days', count(w.observationDays)), row('Lowest SoC', metric(w.lowestSocPct, '%')), row('Median daily low', metric(w.medianMinSocPct, '%')), row('Longest no-full run', count(w.longestNoFullDays, ' d'))]))
    data.sections.push(section('Lifecycle', [row(a ? 'Window observed EFC' : 'Ending estimated EFC', metric(a ? l.periodEfc : l.endingCumulativeEfc, '', 2)), ...(prior ? [row(`Earlier estimated EFC (${shortDate(prior.firstDate)}–${shortDate(prior.throughDate)})`, metric(prior.estimateEfc, '', 2))] : []), row('Charge throughput', metric(l.chargeKwh, ' kWh')), ...(l.highSocHoursAbove90 !== null ? [row('Observed above 90% SoC', metric(l.highSocHoursAbove90, ' h'))] : []), ...(l.highSocHoursAbove95 !== null ? [row('Observed above 95% SoC', metric(l.highSocHoursAbove95, ' h'))] : []), ...(l.stateOfHealthPct !== null ? [row('State of health', metric(l.stateOfHealthPct, '%'))] : [])]))
    data.sections.push(forecastSection(forecast))
    data.sections.push(section('Health', [row('Analytics', h.analytics), row('BMS', h.bms), row('Schneider', h.schneider), row('Weather / forecast', `${h.weather} / ${h.forecast}`), row('Collector / publisher', `${h.collector} / ${h.publisher}`)], result.reasons.includes('daily_source_quality_not_ok') ? ['At least one daily source did not meet its quality policy. Check battery and PV coverage, and any withheld fields, separately below.'] : []))
    if (a) {
      data.notes.push(`Qualified observations: ${a.windowStart} to ${a.windowEndExclusive} (end exclusive). ${a.daysPresent} days present; ${a.missingDays} missing. Latest battery coverage ${metric(a.latestBatteryCoverage === null ? null : a.latestBatteryCoverage * 100, '%')}; PV coverage ${metric(a.latestPvCoverage === null ? null : a.latestPvCoverage * 100, '%')}.`)
      data.notes.push(`Policy ${a.policy}; collection began ${a.cutover}. Revision ${a.latestRevision?.id ?? 'unavailable'}. EFC is observed throughput within this window, not lifetime use. Legacy estimates are excluded from observed totals. ${ac ? 'DC PV and AC load cannot be subtracted into a valid balance.' : 'Load balance is unavailable pending qualified inverter-output receipts; inverter output represents household load only while all loads remain inverter-served.'}`)
      if (l.highSocHoursAbove90 !== null) data.notes.push('High-SoC hours count observed atomic BMS intervals in this window. They are published only when every selected day has at least 90% source coverage; they are not a lifetime total.')
      if (prior) data.notes.push(`Earlier estimate: ${prior.days} consecutive recorded days in this bank epoch, with ${prior.insufficientDataDays} insufficient-data day. It is a dated legacy estimate, not a BMS lifetime count, and is not added to observed EFC.`)
      if (ac) data.notes.push(`AC load ${ac.status}: ${ac.latest?.date ?? 'no completed day'}; coverage ${metric(ac.latest === null ? null : ac.latest.coverage * 100, '%')}; revision ${ac.latest?.revision.id ?? 'unavailable'}. Inverter output represents household load only while all loads remain inverter-served, without bypass or generator supplementation.`)
    } else data.notes.push('EFC uses measured charge/discharge energy over available bank-epoch history, not the BMS lifetime cycle count. Daily SoC range does not count repeated partial cycles.')
    if (b.status === 'degraded') data.notes.push('The latest day is incomplete; daily battery values may change.')
    data.notes.push('Missing qualified measurements remain pending; no values are filled from unrelated telemetry.')
  }
  return data
}
