// A scored example from a different, expired forecast can only appear under
// its own dated heading. It is never an alternative, current advice or a fit.
import { dirname, resolve } from 'node:path'
import { uniqueObjectKeys } from '../../lib/household/observation.js'
import { readObservation } from '../../lib/household/observationServer.js'
import { verifyWireIdentity, wireTree } from '../../lib/household/stateIntegrity.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'
import { localDateAt } from '../../lib/weather/forecastDetail.js'
import { nextDate, selectedPvMidnight } from '../../lib/energy/selectedDailyPv.js'

const timestamp = new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE, month: 'short', day: 'numeric',
  hour: 'numeric', minute: 'numeric', second: 'numeric', timeZoneName: 'short' })
const fmt = time => timestamp.format(Date.parse(time))
const digest = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
const descriptors = [
  ['air', 'Hall at the end', '°F', 1], ['ac', 'AC over the hour', 'kWh', 2], ['soc', 'Battery at the end', '%', 1],
]

function render(row, [key, label, unit, digits], seconds) {
  const { forecast, actual, error, source_id: source, status } = row
  if (forecast !== null && !Number.isFinite(forecast)) return null
  if (status === 'exposure_unresolved') {
    if (!digest(source) || ![forecast, actual, error].every(Number.isFinite) ||
        (key === 'ac' && seconds !== 3600) || Math.abs(forecast - actual - error) > 1e-9) return null
  } else if (!['missing', 'unqualified', 'forecast_unavailable'].includes(status) ||
      actual !== null || error !== null || source !== null) return null
  const val = v => Number.isFinite(v) ? v.toFixed(digits) + ' ' + unit : 'Unavailable'
  return { label, forecast: val(forecast), actual: val(actual), error: val(error) }
}

export async function dayReview(raw, nowMs) {
  try {
    if (typeof raw !== 'string' || Buffer.byteLength(raw) > 8192) return null
    uniqueObjectKeys(raw)
    const r = JSON.parse(raw)
    if (r.schema !== 'earthship-household-day-review/v1' || r.scenario_id !== 'baseline' ||
        r.training_allowed !== false || r.automatic_actuation !== false || typeof r.comparison_issued !== 'boolean' ||
        r.delivered !== null || r.response !== null || r.alternative_outcome !== null ||
        ![r.state_id, r.bundle_id, r.decision_id, r.review_id, r.confirmed_state_id, r.checkpoint,
          r.confirmation, r.view_sha256].every(digest) ||
        !await verifyWireIdentity(raw, wireTree(raw), 'view_sha256', r.view_sha256)) return null
    const [issue, confirmed, expiry, start, end, known] = [r.origin, r.confirmed_at, r.valid_until, r.start, r.end, r.as_of].map(Date.parse)
    const today = localDateAt(nowMs, HOUSEHOLD_TIMEZONE)
    if (!(issue <= confirmed && confirmed < expiry && expiry <= start && start + 3600000 === end &&
        end === issue + 6 * 3600000 && end <= known && known <= nowMs) ||
        nextDate(localDateAt(issue, HOUSEHOLD_TIMEZONE)) !== today || issue !== selectedPvMidnight(today) - 15 * 3600000 + 15000 ||
        localDateAt(known, HOUSEHOLD_TIMEZONE) !== today) return null
    const rows = descriptors.map(d => render(r.hold[d[0]], d, r.covered_ac_seconds))
    if (!rows.every(Boolean)) return null
    return { until: selectedPvMidnight(nextDate(today)), reviewId: r.review_id, bundleId: r.bundle_id, checkpoint: r.checkpoint,
      data: { issued: fmt(r.origin), expired: fmt(r.valid_until), window: fmt(r.start) + ' – ' + fmt(r.end),
        assessed: fmt(r.as_of), rows, basis: r.comparison_issued
          ? 'Issued baseline with a shadow comparison.' : 'Issued baseline. The comparison was reconstructed later.' } }
  } catch { return null }
}

// Only a deliberately provisioned review accompanies an existing report.
export async function readDayReview(path, nowMs) {
  if (!path) return null
  let report = null
  try {
    await readObservation(path, nowMs, async raw => { report = await dayReview(raw, nowMs); return report }, 8192)
    return report
  } catch { return null }
}


// A review displayed next to live data must belong to this same store.
// Verify both independently retained roots. Never follow a path in the view.
export async function readConfirmedDayReview(pointer, nowMs) {
  const dir = dirname(pointer)
  const path = resolve(dir, '../calibrated-energy/last-shared-day-review.json')
  try {
    const raw = await readObservation(path, nowMs, () => true, 8192)
    const view = await dayReview(raw, nowMs)
    if (!view) return null
    const r = JSON.parse(raw)
    if (!r.comparison_issued) return null
    async function confirmation(id) {
      const wire = await readObservation(resolve(dir, 'state-emissions', id + '.json'), nowMs, () => true, 4096)
      uniqueObjectKeys(wire)
      const m = JSON.parse(wire)
      if (m.schema !== 'earthship-confirmed-shared-state/v1' || m.state_id !== id ||
        m.root_readback_verified !== true || m.issued !== true || m.automatic_actuation !== false ||
        !(Date.parse(m.root_published_at) <= Date.parse(m.confirmed_at) && Date.parse(m.confirmed_at) <= nowMs) ||
        !digest(m.confirmation_id) || !await verifyWireIdentity(wire, wireTree(wire), 'confirmation_id', m.confirmation_id))
        throw Error('Unconfirmed retrospective view')
      return m
    }
    const [before, after] = await Promise.all([confirmation(r.state_id), confirmation(r.confirmed_state_id)])
    return before.bundle_id === r.bundle_id && before.confirmed_at === r.confirmed_at &&
      after.confirmation_id === r.confirmation && Date.parse(r.as_of) <= Date.parse(after.root_published_at)
      ? view : null
  } catch { return null }
}
