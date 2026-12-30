// Projection of one verified issue. Never join the retained weather display,
// a current meter, or a reconstructed surface to an issued product.
import { selectForecastProduct } from '../../lib/household/state.js'
import { rollingEnergy, energyBuckets, sharedStorageForecast, unusedPotential } from '../../lib/household/stateViews.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'
import { localDateAt } from '../../lib/weather/forecastDetail.js'
import { nextDate, selectedPvMidnight } from '../../lib/energy/selectedDailyPv.js'
import { forecastLineage } from './forecastLineage.js'

const HOUR = 3600000
const clock = new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE, weekday: 'short',
  hour: 'numeric', minute: '2-digit', second: '2-digit', timeZoneName: 'short' })
const axis = new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE, hour: 'numeric', minute: '2-digit', timeZoneName: 'short' })
const absent = 'Unavailable'
const fmt = (value, unit, n = 1) => Number.isFinite(value) ? value.toFixed(n) + ' ' + unit : absent
const site = {
  horizontal_irradiation: ['site', 'provider_horizontal', 'kWh_m2', 'Horizontal', 'kWh/m²'],
  array_irradiation: ['pv_array', 'array_plane', 'kWh_m2', 'Array plane', 'kWh/m²'],
  direct_sun_duration: ['site', 'visible_beam', 's', 'Direct sun', 'min'],
  glass_irradiation: ['front_glazing', 'glass_plane', 'kWh_m2', 'Glass plane', 'kWh/m²'],
  unshaded_heat: ['front_glazing', 'solar_heat_potential', 'kWh_th', 'Unshaded', 'kWhₜₕ'],
  partial_heat_lower: ['front_glazing', 'estimated_opening_no_covered_gain', 'kWh_th', 'Opaque cover', 'kWhₜₕ'],
}
const response = {
  potential_pv: ['pv_array', 'array_dc', 'kWh', 'Array DC', 'kWh'],
  captured_pv: ['pv_array', 'modeled_capture', 'kWh', 'Capture', 'kWh'],
  household_demand: ['household', 'inverter_ac_output', 'kWh', 'AC load', 'kWh'],
  reported_soc: ['battery_bank', 'nominal_storage', 'percent', 'Battery', '%', 'point'],
  air_temperature: ['hallway', 'model_state', 'degF', 'Hall', '°F', 'point'],
  mass_temperature: ['mass_proxy', 'model_state', 'degF', 'Mass proxy', '°F', 'point'],
}

function nextMidnight(origin) {
  const date = localDateAt(origin, HOUSEHOLD_TIMEZONE)
  return selectedPvMidnight(nextDate(date))
}

function current(state, nowMs, definitions) {
  const bundle = state.forecast, result = {}
  for (const [target, [entity, scope, unit, , , kind = 'interval_total']] of Object.entries(definitions)) {
    const p = selectForecastProduct(state, { product: target, nowMs, scenarioId: 'baseline' })
    if (p?.origin !== bundle.origin || p.entity_id !== entity || p.physical_scope !== scope ||
        p.unit !== unit || p.temporal_kind !== kind || !p.intervals.length ||
        Date.parse(p.intervals[0].start) !== Date.parse(p.origin)) continue
    result[target] = p
  }
  return result
}

// The glazing v1 owner uses a common daylight opening fraction. Infer the
// assumption only from a consistent pair of issued integrals. A sunless
// window tells us nothing about that fraction. Never read preview positions.
function openingFraction(p) {
  const heat = p.unshaded_heat?.intervals, covered = p.partial_heat_lower?.intervals
  if (!heat || !covered) return null
  const peak = heat.reduce((j, r, i) => r.value > heat[j].value ? i : j, 0)
  if (heat[peak].value <= 1e-8) return null
  const fraction = covered[peak].value / heat[peak].value
  return heat.every((r, i) => Math.abs(r.value * fraction - covered[i].value) <= 1e-8)
    ? fraction : null
}

function siteProducts(state, nowMs) {
  const p = current(state, nowMs, site)
  const anchor = p.horizontal_irradiation
  if (!anchor || anchor.model_id !== 'site_resource_glazing_v1' || anchor.parent_ids?.length !== 4 ||
      state.forecast.component_status?.site_sunlight?.available !== true) return {}
  for (const [name, row] of Object.entries(p)) {
    if (row.feature_set_id !== anchor.feature_set_id || row.model_id !== anchor.model_id ||
        row.parent_ids?.length !== 4 || row.parent_ids.some((id, i) => id !== anchor.parent_ids[i]) ||
        row.intervals.length > 24 || row.intervals.some(({ start, end, value }) =>
          Date.parse(end) - Date.parse(start) !== HOUR || value < 0 || (name === 'direct_sun_duration' && value > 3600))) {
      delete p[name]
    }
  }
  if (!p.horizontal_irradiation) return {}
  const plane = p.glass_irradiation
  for (const name of ['unshaded_heat', 'partial_heat_lower']) {
    if (!plane || p[name]?.configuration_id !== plane.configuration_id || p[name].intervals.length !== plane.intervals.length) {
      delete p[name]
    }
  }
  if (!p.unshaded_heat || p.partial_heat_lower?.intervals.some((r, i) => r.value > p.unshaded_heat.intervals[i].value)) {
    delete p.partial_heat_lower
  }
  return p
}

// Hourly values end at the same instant. Off-grid storage extrema are
// preserved separately in the summary, never treated as hourly samples.
function valuesFor(p, origin, ends) {
  if (!p) return ends.map(() => null)
  if (p.temporal_kind === 'point') {
    const values = new Map(p.intervals.map(r => [Date.parse(r.end), r.value]))
    return ends.map(t => values.get(t) ?? null)
  }
  const end = Math.min(Date.parse(p.horizon_end), ends.at(-1))
  const series = rollingEnergy(p, origin, end, p.unit)
  if (!series) return ends.map(() => null)
  const totals = energyBuckets(series, origin, HOUR)
  return ends.map((t, i) => {
    if (t > end || !totals.has(i)) return null
    return p.unit === 's' ? totals.get(i) / 60 : totals.get(i)
  })
}

function prepDetail(products, definitions, origin, ends, storage) {
  const columns = [], lines = [], coverage = [], readings = {}
  for (const [target, [, , , label, unit]] of Object.entries(definitions)) {
    const values = valuesFor(products[target], origin, ends)
    const finite = values.filter(Number.isFinite)
    const count = finite.length
    const p = products[target]
    readings[target] = values
    columns.push({ label, unit })
    coverage.push({ label, coverage: count + ' / 24 h', model: p?.model_id ?? absent,
      configuration: p?.configuration_id ?? absent })
    if (count > 1 && ['unshaded_heat', 'potential_pv', 'reported_soc', 'air_temperature'].includes(target)) {
      // Keep any first cutoff and sub-hour trough even when the next hourly gauge recovers.
      const points = target === 'reported_soc' ? storage.points.filter(([t]) => t <= ends.at(-1))
        : ends.map((t, i) => [t, values[i]])
      const full = points.map(([, v]) => v).filter(Number.isFinite)
      const low = Math.min(...full).toFixed(1), high = Math.max(...full).toFixed(1)
      const range = (low === high ? low : low + '–' + high) + ' ' + unit
      lines.push({ label, unit, range, plot: { displayId: p.product_id, connectNulls: false, curve: false,
        points, xAxis: { min: origin, max: ends.at(-1) } } })
    }
  }
  const rows = ends.map((at, i) => ({ at: axis.format(at), values: Object.values(readings).map(
    values => Number.isFinite(values[i]) ? values[i].toFixed(2) : '—') }))
  return { columns, lines, rows, coverage, readings }
}

function summary(products, values, { ends, storage, origin, midnight, nowMs, reserve, comfort, opening }) {
  const total = (key, stop = ends.at(-1)) => {
    const p = products[key]
    return p && stop > nowMs ? rollingEnergy(p, origin, stop, p.unit)?.total ?? null : null
  }
  const day = total('unshaded_heat', midnight)
  const lower = total('partial_heat_lower', midnight)
  const lowerLabel = opening === null ? 'Opaque cover · partial opening to midnight'
    : 'Opaque cover · assumed ' + (opening * 100).toFixed(1) + '% open to midnight'
  const pv = total('potential_pv'), capture = total('captured_pv')
  const waste = unusedPotential(pv, capture)
  const firstCapture = products.captured_pv?.intervals.find(r => r.value > 0 && Date.parse(r.start) < ends.at(-1))
  const firstWindow = firstCapture && Date.parse(firstCapture.end) <= ends.at(-1)
    ? axis.format(Date.parse(firstCapture.start)) + ' to ' + axis.format(Date.parse(firstCapture.end))
    : capture === 0 ? 'None projected' : absent
  const array = values.potential_pv
  const peak = array.every(Number.isFinite) ? Math.max(...array) : null
  const maximum = peak > 0 ? fmt(peak, 'kW DC', 2) + ' · hour ending ' + axis.format(ends[array.indexOf(peak)])
    : peak === 0 ? 'No generation projected' : absent
  const air = values.air_temperature
  const span = values.direct_sun_duration
  let direct = absent
  if (span.every(Number.isFinite)) {
    const first = span.findIndex(m => m > 0), last = span.findLastIndex(m => m > 0)
    const minutes = span.reduce((a, b) => a + b, 0)
    direct = first < 0 ? 'None projected' : fmt(minutes, 'min', 0) + ' · first hour starting ' +
      axis.format(ends[first] - HOUR) + ' · last ending ' + axis.format(ends[last])
  }
  const extreme = (points, compare, unit) => {
    if (!points.length || points.some(([, v]) => !Number.isFinite(v))) return absent
    const [time, value] = points.reduce((a, b) => compare(a[1], b[1]) ? b : a)
    return fmt(value, unit) + ' at ' + clock.format(time)
  }
  const lowest = (a, b) => a > b
  const temperatures = air.map((v, i) => [ends[i], v])
  const soc = storage?.points.filter(([at]) => at <= ends.at(-1)) ?? []
  // A nominal threshold hit is visible even when human advice is absent.
  // Do not infer a crossing time between the original points or a safe state.
  const hit = soc.find(([, v]) => v <= 10)
  const recharge = soc.find(([, v], i) => i && v > soc[i - 1][1])
  const trough = soc.reduce((a, b) => !a || b[1] < a[1] ? b : a, null)
  const recovery = trough && soc.find(([at, v]) => at > trough[0] && v > trough[1])
  // Only show "morning" when we cover all local 04–09 endpoint samples.
  // These wall-clock hours are outside Denver's DST transition.
  const tomorrow = nextMidnight(midnight)
  const morningEnd = origin < midnight - 18 * HOUR ? midnight : tomorrow
  const morning = temperatures.filter(([t]) => t >= morningEnd - 20 * HOUR && t < morningEnd - 15 * HOUR)
  const overnight = soc.filter(([t]) => t >= (morningEnd === midnight ? origin : midnight - 6 * HOUR) &&
    t <= morningEnd - 18 * HOUR)
  const nightLow = ends.at(-1) >= morningEnd - 18 * HOUR ? extreme(overnight, lowest, '%') : absent
  // Earlier issuers have an independent hallway forecast. Keep that
  // useful on the overview without implying any measured glass exposure.
  const hallHigh = air.every(Number.isFinite) ? Math.max(...air) : null
  const heatLabel = day !== null ? 'Glass to midnight · ' + fmt(day, 'kWhₜₕ')
    : hallHigh !== null ? 'Hall high · 24 h · ' + fmt(hallHigh, '°F') : 'Solar detail'
  const pvLabel = pv === null ? 'Solar detail' : 'Array · 24 h · ' + fmt(pv, 'kWh DC')
  // The issued surface integral bounds the opportunity during a delay.
  // It cannot identify the state, transmission or response of a shade.
  const initial = values.unshaded_heat.slice(0, 2)
  const exposure = initial.every(Number.isFinite)
    ? fmt(initial[0] + initial[1], 'kWhₜₕ') + ' across all glass if fully uncovered'
    : absent
  const shadeReview = {
    status: 'withheld', selectedWindows: [],
    label: 'Hold, close now or wait?',
    basis: 'No windows selected. The usual routine has no verified positions in this issue. Preview settings do not measure the shades.',
    exposure: 'First two hours from issue, ending ' + axis.format(ends[1]) + ' · ' + exposure,
    reason: 'The effect of closing now versus waiting on tonight’s temperature and battery is unknown. We lack verified shade transmission and a measured response.',
    limits: 'Manual review only. Bathroom and Bedroom stay excluded when the override is on or unknown. No movement is scheduled.',
  }
  return { heatLabel, pvLabel, shadeLabel: 'Shade outlook', shadeReview, metrics: [
    ['Direct sun · 24 h', direct],
    ['Unshaded heat to midnight', fmt(day, 'kWhₜₕ')],
    [lowerLabel, fmt(lower, 'kWhₜₕ')],
    ['Hall high · 24 h', extreme(temperatures, (a, b) => a < b, '°F')],
    ['Next morning low · 4–9 AM', morning.length === 5 ? extreme(morning, lowest, '°F') : absent],
    ['Stored heat release', absent],
    ['Comfort outlook', comfort ?? absent],
    ['Array potential · 24 h', fmt(pv, 'kWh DC')],
    ['Array to midnight', fmt(total('potential_pv', midnight), 'kWh DC')],
    ['Capture to midnight', fmt(total('captured_pv', midnight), 'kWh DC')],
    ['First positive capture interval · 24 h', firstWindow],
    ['Peak hourly average · 24 h', maximum],
    ['Modeled capture · 24 h', fmt(capture, 'kWh DC')],
    ['Potential unused · 24 h', fmt(waste, 'kWh DC')],
    ['AC demand · 24 h', fmt(total('household_demand'), 'kWh AC')],
    ...(reserve?.cutoffLabel ? [['First planning cutoff', reserve.cutoffLabel]]
      : hit ? [['First modeled point at or below 10% · 24 h', clock.format(hit[0])]] : []),
    ['Battery low · 24 h', extreme(soc, lowest, '%')],
    ['Night low · 6 PM to 6 AM, from issue', nightLow],
    ['First projected charge rise', recharge ? clock.format(recharge[0]) : soc.length ? 'No rise projected' : absent],
    ['Rise after lowest point · 24 h', recovery ? clock.format(recovery[0]) : trough ? 'None in this window' : absent],
    ['Reserve assessment', reserve?.label ?? absent],
  ] }
}

export function prepareSolarOutlook(state, { nowMs = Date.now(), advice, yesterday } = {}) {
  const bundle = state?.forecast
  if (bundle?.scenario_id !== 'baseline' || !Number.isFinite(nowMs)) return null
  const origin = Date.parse(bundle.origin), ends = Array.from({ length: 24 }, (_, i) => origin + (i + 1) * HOUR)
  const midnight = nextMidnight(origin)
  const resource = siteProducts(state, nowMs), effects = current(state, nowMs, response)
  const opening = openingFraction(resource)
  if (opening === null && resource.unshaded_heat?.intervals.some(r => r.value > 1e-8)) {
    delete resource.partial_heat_lower
  }
  const storage = effects.reported_soc && sharedStorageForecast(state, nowMs)
  if (!storage) delete effects.reported_soc
  const products = { ...resource, ...effects }, selected = Object.values(products)
  if (!selected.length) return null
  const weather = bundle.weather && Date.parse(bundle.weather.available_at) <= nowMs &&
    Date.parse(bundle.weather.valid_until) > nowMs ? bundle.weather : null
  const solar = forecastLineage(bundle, Object.values(resource), { includeWeather: !!weather }).lineage
  const results = forecastLineage(bundle, Object.values(effects)).lineage
  if (!solar || !results) return null
  const advisory = advice?.provenance
  const currentAdvice = advisory?.bundleId === bundle.bundle_id && advisory.stateId === state.state_id &&
    advisory.advisoryId === state.advisories?.advisory_id && advisory.inputSnapshotId === bundle.input_snapshot_id &&
    (advisory.scenarioId === bundle.scenario_id || advisory.scenarioId === null) &&
    state.applicability?.products?.advisories?.available !== false &&
    Date.parse(state.advisories?.valid_until) > nowMs && advice.nextEvaluationAt > nowMs
  const reserve = storage && currentAdvice ? advice.energyOutlook : null
  const comfort = effects.air_temperature && currentAdvice && advisory.scenarioId === 'baseline'
    ? advice.comparisonText : null
  const adviceUntil = reserve || comfort
    ? Math.min(advice.nextEvaluationAt, Date.parse(state.advisories.valid_until)) : Infinity
  const historical = yesterday?.until > nowMs && yesterday.bundleId !== bundle.bundle_id ? yesterday : null
  const stop = Math.min(Date.parse(bundle.valid_until), ...selected.map(p => Date.parse(p.valid_until)),
    weather ? Date.parse(weather.valid_until) : Infinity, adviceUntil, historical?.until ?? Infinity)
  if (!(stop > nowMs)) return null
  const { readings, ...detail } = prepDetail(products, { ...site, ...response }, origin, ends, storage)
  const parent = resource.horizontal_irradiation
  const uncertainty = !parent ? 'This issue has no current surface forecast.' :
    bundle.component_status?.solar_heat?.available ? 'Terrain and glazing are estimates. Covered glass is assumed opaque for the lower example.' :
      'Partial solar coverage. Unknown hours are excluded from display and prevent full totals.'
  const weatherRun = weather ? weather.native_forecast_id.slice(0, 12) + ' · known ' + clock.format(Date.parse(weather.known_at)) : absent
  const data = {
    schema: 'earthship-solar-outlook/v1', automatic_actuation: false,
    issue: clock.format(origin), valid: clock.format(stop), weatherRun, uncertainty,
    reference: bundle.bundle_id.slice(0, 12), resource: parent?.feature_set_id.slice(0, 12) ?? absent,
    previous: historical?.data ?? null,
    ...summary(products, readings, { ends, storage, origin, midnight, nowMs, reserve, comfort, opening }), ...detail,
  }
  const validUntil = new Date(stop).toISOString()
  const projection = { data, validUntil, nextEvaluationAt: Math.min(midnight > nowMs ? midnight : Infinity, historical?.until ?? Infinity, stop),
    provenance: { stateId: state.state_id, bundleId: bundle.bundle_id, origin: bundle.origin, sourceValidUntil: validUntil,
      availableAt: bundle.available_at, advisoryId: reserve || comfort ? advisory.advisoryId : null,
      resourceId: parent?.feature_set_id ?? null, weatherRun: weather?.native_forecast_id ?? null,
      knownAt: weather?.known_at ?? null, solar, results, automaticActuation: false,
      historical: historical ? { reviewId: historical.reviewId, bundleId: historical.bundleId, checkpoint: historical.checkpoint } : null,
      products: selected.map(p => ({ target: p.target, model: p.model_id, configuration: p.configuration_id,
        unit: p.unit, availableAt: p.available_at, computedAt: p.computed_at, validUntil: p.valid_until,
        quality: p.quality, through: p.horizon_end, productId: p.product_id })) } }
  if (Buffer.byteLength(JSON.stringify(projection)) > 32768) throw Error('Solar outlook bound exceeded')
  return projection
}
