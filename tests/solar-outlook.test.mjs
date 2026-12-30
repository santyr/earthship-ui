import test from 'node:test'
import assert from 'node:assert/strict'
import { sharedEnergyForecast } from '../src/lib/household/stateViews.js'
import { solarIssue } from './fixtures/solar-issue.mjs'
import { prepareSolarOutlook } from '../src/server/presentation/solarOutlook.js'

const project = state => prepareSolarOutlook(state, { nowMs: Date.parse(state.forecast.origin) + 20000 })
const metric = (view, key) => view.data.metrics.find(([name]) => name.startsWith(key))[1]
const select = (s, key) => s.forecast.products.find(p => p.target === key)

test('issued sunlight, capture, AC and hallway stay aligned with bounded references and no action authority', () => {
  const state = solarIssue()
  const proof = structuredClone(state)
  const output = project(state)
  assert.deepEqual(state,proof)
  assert.equal(output.data.automatic_actuation, false)
  assert.equal(output.data.rows.length,24)
  assert.deepEqual(output.data.lines.map(row => row.range),
    ['0.0–10.0 kWhₜₕ', '0.0–2.5 kWh', '65.5–91.0 %', '69.2–76.0 °F'])
  assert.equal(output.data.columns.length,12)
  assert.equal(output.provenance.solar.products.length,6)
  assert.equal(output.provenance.results.products.length,6)
  assert.equal(output.provenance.resourceId,state.forecast.products[0].feature_set_id)
  assert.equal(metric(output,'Array potential'),'17.5 kWh DC')
  assert.equal(metric(output,'Modeled capture'),'14.0 kWh DC')
  assert.equal(metric(output,'Potential unused'),'3.5 kWh DC')
  assert.equal(metric(output,'AC demand'),'12.0 kWh AC')
  assert.equal(metric(output,'Unshaded heat'),'80.0 kWhₜₕ')
  assert.equal(metric(output,'Opaque cover'),'60.0 kWhₜₕ')
  assert.match(metric(output,'Direct sun'),/^273 min/)
  assert.match(metric(output,'Hall high'),/^76.0 °F/)
  assert.match(metric(output,'Night low'),/^71\.5 %/)
  assert.equal(metric(output,'Reserve assessment'),'Unavailable')
  assert.ok(Buffer.byteLength(JSON.stringify(output)) <= 32768)
  assert.equal(prepareSolarOutlook(state,{nowMs: Date.parse(state.forecast.valid_until)}),null)
})

test('missing or mismatched resource never fabricates heat and keeps independent forecasts', () => {
  for (const mutate of [
    s => {s.forecast.products.splice(0,6)},
    s => {select(s,'glass_irradiation').parent_ids[1] = 'f'.repeat(64)},
    s => {select(s,'unshaded_heat').feature_set_id = 'f'.repeat(64)},
    s => {select(s,'glass_irradiation').origin = '2026-12-30T15:00:15Z'},
    s => {select(s,'unshaded_heat').intervals.splice(3)},
    s => {s.applicability = {products: {unshaded_heat:{available:false}}}},
    s => {select(s,'unshaded_heat').valid_until = s.forecast.origin},
  ]) {
    const s = solarIssue()
    mutate(s)
    const result = project(s)
    assert.equal(metric(result,'Unshaded heat'),'Unavailable')
    assert.equal(metric(result,'Opaque cover'),'Unavailable')
    assert.equal(metric(result,'Array potential'),'17.5 kWh DC')
    assert.equal(result.data.rows[12].values[4],'—')
  }
})

test('an earlier issue has its own hall forecast, with no inferred glass exposure', () => {
  const s = solarIssue()
  s.forecast.products.splice(0, 6)
  let output = project(s)
  assert.equal(output.provenance.resourceId, null)
  assert.equal(output.data.heatLabel, 'Hall high · 24 h · 76.0 °F')
  assert.equal(output.data.pvLabel, 'Array · 24 h · 17.5 kWh DC')
  assert.equal(metric(output, 'Unshaded heat'), 'Unavailable')
  select(s,'air_temperature').intervals.pop()
  output = project(s)
  assert.equal(output.data.heatLabel, 'Solar detail')
  assert.equal(metric(output, 'Hall high'), 'Unavailable')
  assert.equal(output.data.pvLabel, 'Array · 24 h · 17.5 kWh DC')
})

test('night, midnight and hourly endpoints use elapsed Denver hours across DST', () => {
  for (const [origin,hours] of [['2026-03-08T07:00:00.000Z',23],['2026-11-01T06:00:00.000Z',25]]) {
    const s=solarIssue(origin)
    for (const r of select(s,'unshaded_heat').intervals) r.value = 10
    const view=project(s)
    assert.equal(metric(view,'Unshaded heat'),hours===23?'230.0 kWhₜₕ':'Unavailable')
    assert.equal(new Set(view.data.rows.map(r=>r.at)).size,24)
    assert.match(metric(view,'Next morning'),/°F/)
  }
})

test('an off-grid storage trough survives projection while partial AC stays unavailable', () => {
  const s = solarIssue()
  const soc = select(s, 'reported_soc')
  const pv = select(s,'potential_pv')
  const mid = '2026-12-31T03:20:15.000Z'
  for (const [p, x] of [[soc,18],[pv,0]]) {
    const original=p.intervals[11]
    assert.ok(Date.parse(original.start) < Date.parse(mid) && Date.parse(mid) < Date.parse(original.end))
    p.intervals.splice(11,1,{...original, end:mid, value:x},{...original, start:mid})
  }
  select(s,'household_demand').intervals.pop()
  const output=project(s)
  assert.match(metric(output,'Night low'),/^18\.0 %/)
  assert.equal(metric(output,'AC demand'),'Unavailable')
  assert.equal(output.data.rows.at(-1).values[8],'—')
  assert.equal(metric(output,'Potential unused'),'3.5 kWh DC')
  const battery = output.data.lines.find(p=>p.label==='Battery')
  assert.equal(battery.plot.points.length,26)
  assert.equal(battery.plot.xAxis.min,Date.parse(s.forecast.origin))
  assert.deepEqual(battery.plot.points.find(([t])=>t===Date.parse(mid)), [Date.parse(mid),18])
  assert.match(battery.range,/^18\.0–/)
  assert.match(metric(output,'Rise after lowest'),/9:00:15 PM/)
})

test('a new projection at midnight withdraws the previous day total without renewing other products', () => {
  const issue='2026-12-31T06:55:00.000Z'
  const s=solarIssue(issue)
  const before=project(s)
  const midnight=Date.parse('2026-12-31T07:00:00Z')
  assert.equal(before.nextEvaluationAt,midnight)
  assert.equal(metric(before,'Unshaded heat'),'0.8 kWhₜₕ')
  const after=prepareSolarOutlook(s,{nowMs:midnight})
  assert.equal(metric(before,'Capture to midnight'),'0.2 kWh DC')
  assert.equal(metric(before,'Array to midnight'),'0.2 kWh DC')
  assert.equal(metric(after,'Unshaded heat'),'Unavailable')
  assert.equal(metric(after,'Capture to midnight'),'Unavailable')
  assert.equal(metric(after,'Array to midnight'),'Unavailable')
  assert.equal(metric(after,'Array potential'),metric(before,'Array potential'))
  assert.equal(after.validUntil,before.validUntil)
  assert.equal(project({forecast:{...s.forecast,scenario_id:'candidate'}}),null)
})

test('comfort text and reserve use the original issue, preference owner and earlier deadline', async () => {
  const { prepareHouseholdAdvice } = await import('../src/server/presentation/householdAdvice.js')
  const s = solarIssue()
  const f = s.forecast, nowMs = Date.parse(f.origin) + 20_000
  const until = new Date(nowMs+60_000).toISOString()
  s.published_at = f.origin
  const text = 'Hallway under the approved minimum at 10 AM.'
  s.advisories = {
    schema:'earthship-household-advisory/v1', automatic_actuation:false,
    evaluated_at:f.origin, valid_until:until, policy_id:'d'.repeat(64), advisory_id:'c'.repeat(64),
    input_snapshot_id:f.input_snapshot_id, bundle_id:f.bundle_id, scenario_id:'baseline',
    reasons:['retained_baseline_comfort_comparison'], suggestions:[{domains:['thermal'],text}],
    outlook:{status:'on_track',reason:'reserve_supported',valid_until:until,
      minimum_soc_pct:70, minimum_at:f.origin, first_cutoff_at:null, improvement_started_at:null,
      improvement_issues:[], last_valid_status:null, last_valid_issue_id:null},
  }
  const advice = prepareHouseholdAdvice(s,nowMs)
  assert.equal(advice.comparisonText,text)
  const accepted = prepareSolarOutlook(s,{nowMs,advice})
  assert.equal(metric(accepted,'Comfort'),text)
  assert.equal(accepted.validUntil,until)
  assert.equal(accepted.provenance.advisoryId,s.advisories.advisory_id)
  assert.match(metric(accepted,'Peak hourly'),/^2\.50 kW DC/)
  for (const stale of [{state_id:'a'.repeat(64)}, {applicability:{products:{advisories:{available:false}}}},
    {advisories:{...s.advisories,advisory_id:'e'.repeat(64)}}]) {
    const later = prepareSolarOutlook({...s,...stale},{nowMs,advice})
    assert.equal(metric(later,'Comfort'),'Unavailable')
    assert.equal(metric(later,'Reserve assessment'),'Unavailable')
    assert.equal(metric(later,'Array potential'),'17.5 kWh DC')
  }
  const late = prepareSolarOutlook(s,{nowMs:Date.parse(until),advice})
  assert.equal(metric(late,'Comfort'),'Unavailable')
  assert.equal(late.provenance.advisoryId,null)
  s.advisories.reasons = []
  assert.equal(prepareHouseholdAdvice(s,nowMs).comparisonText,null)
})

test('unsupported capture arithmetic cannot be shown as zero unused power', () => {
  const s = solarIssue()
  select(s,'captured_pv').intervals[0].value += 5
  assert.equal(metric(project(s),'Potential unused'),'Unavailable')
  const energy = sharedEnergyForecast(s, Date.parse(s.forecast.origin)+20000)
  assert.equal(energy.curtailment24hKwh,null)
  assert.equal(energy.curtailmentPct,null)
  select(s,'potential_pv').intervals.pop()
  assert.equal(metric(project(s),'Peak hourly'),'Unavailable')
})

test('the delay example is limited to unshaded exposure with no window action or inferred benefits', () => {
  const s = solarIssue()
  const review = project(s).data.shadeReview
  assert.equal(review.status, 'withheld')
  assert.deepEqual(review.selectedWindows, [])
  assert.match(review.exposure, /20\.0 kWhₜₕ across all glass if fully uncovered/)
  assert.match(review.reason, /unknown/)
  assert.match(review.limits, /No movement is scheduled/)
  select(s, 'unshaded_heat').intervals.splice(1)
  assert.match(project(s).data.shadeReview.exposure, /Unavailable/)
})

test('first capture and first gauge rise are independent and a bright ending cannot hide the trough', () => {
  const s = solarIssue()
  const capture = select(s,'captured_pv').intervals
  for (const v of capture.slice(0, 3)) v.value = 0
  const battery = select(s,'reported_soc')
  battery.initial_value = 85
  const points = [70,10,9,9,15]
  battery.intervals.forEach((row,i) => { row.value = points[i] ?? 95 })
  const v = project(s)
  const warning = 'First modeled point at or below 10%'
  assert.match(metric(v,warning), /11:00:15 AM/)
  assert.ok(v.data.metrics.findIndex(([s])=>s.startsWith(warning)) <
    v.data.metrics.findIndex(([s])=>s.startsWith('Rise after lowest')))
  assert.equal(metric(v,'Reserve assessment'), 'Unavailable')
  assert.match(metric(v,'Battery low'), /^9\.0 % at .*12:00:15 PM/)
  assert.match(metric(v,'First positive'), /^12:00 PM MST to 1:00 PM MST$/)
  assert.match(metric(v,'Rise after lowest'), /2:00:15 PM/)
  for (const p of capture) p.value = 0
  assert.equal(metric(project(s),'First positive'),'None projected')
  capture.pop()
  assert.equal(metric(project(s),'First positive'),'Unavailable')
})

test('the opening assumption follows both original heat integrals without consulting actual position', () => {
  const s = solarIssue()
  const heading = s => project(s).data.metrics.find(([name])=>name.startsWith('Opaque cover'))[0]
  assert.match(heading(s), /assumed 75\.0% open/)
  for (const row of select(s,'partial_heat_lower').intervals) row.value /= 2
  assert.match(heading(s), /assumed 37\.5% open/)
  select(s, 'partial_heat_lower').intervals[1].value = 3
  assert.equal(metric(project(s), 'Opaque cover'), 'Unavailable')
  assert.equal(metric(project(s), 'Unshaded heat'), '80.0 kWhₜₕ')
  for (const k of ['unshaded_heat', 'partial_heat_lower']) {
    for (const row of select(s,k).intervals) row.value = 0
  }
  assert.doesNotMatch(heading(s), /% open/)
  assert.equal(metric(project(s), 'Opaque cover'), '0.0 kWhₜₕ')
})
