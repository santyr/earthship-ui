import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { createForecastInputsReader } from '../src/server/presentation/forecastInputsReader.js'
import { createMultidayCutoffReader } from '../src/server/presentation/multidayCutoff.js'
import { prepareStorageForecast } from '../src/server/presentation/storageForecast.js'
import { parseHouseholdState } from '../src/lib/household/state.js'

const nowMs = Date.parse('2026-10-31T12:01:00Z')
const candidateValidUntil = '2026-10-31T12:05:00Z'
const originalState = await parseHouseholdState(await readFile(new URL('./fixtures/shared-state-multiday.json', import.meta.url), 'utf8'), { nowMs })

async function createOffer(t, change = () => {}) {
  const directory = await mkdtemp(join(tmpdir(), 'earthship-cutoff-'))
  t.after(() => rm(directory, { recursive: true, force: true }))
  const forecasts = join(directory, 'forecasts')
  await mkdir(forecasts, { mode: 0o700 })
  const core = structuredClone(originalState)
  const forecast = core.forecast
  const offer = {
    status: 'retained',
    origin: forecast.origin,
    receipt_id: 'a'.repeat(64),
    candidate_id: 'b'.repeat(64),
    retention_id: 'c'.repeat(64),
    available_at: new Date(nowMs - 1000).toISOString(),
    available_while_fresh: true,
    operationally_selected: false,
  }
  const original = {
    schema: 'earthship-multiday-energy-receipt/v2',
    receipt_id: offer.receipt_id,
    automatic_actuation: false,
    promotion_allowed: false,
    inputs: { state: { forecast }, cutoff_soc_pct: 10 },
    candidate: {
      status: 'conditional', candidate_id: offer.candidate_id, automatic_actuation: false,
      promotion_allowed: false, near_term_parity_verified: true, bundle_id: forecast.bundle_id,
      forecast_input_snapshot_id: forecast.input_snapshot_id, origin: forecast.origin,
      valid_until: candidateValidUntil, cutoff_soc_pct: 10,
      horizons: { 72: {
        minimum_soc_pct: 8.7, minimum_at: '2026-11-01T04:00:00Z',
        first_cutoff_at: '2026-11-01T02:00:00Z', final_soc_pct: 98,
        predictive_qualification: 'not_established',
      } },
      cutoff_unmet_demand: {
        schema: 'earthship-cutoff-unmet-demand/v1', physical_scope: 'inverter_dc_input', unit: 'kWh',
        predictive_qualification: 'not_established', discharge_floor_soc_pct: 10,
        policy: 'array_potential_offsets_demand_then_storage_discharges_only_above_floor',
        cumulative_modeled_unserved_dc_kwh: { 24: 0.004, 48: 1, 72: 2.5 },
      },
    },
  }
  const checkpoint = {
    forecast_bundle_id: forecast.bundle_id,
    automatic_actuation: false,
    shared_state: { openhab_projection: { status: 'confirmed' }, multiday_candidate: offer },
  }
  change(original, checkpoint)
  const bytes = JSON.stringify(original)
  const pin = createHash('sha256').update(bytes).digest('hex')
  const path = join(forecasts, pin + '.multiday-energy-v2.json')
  const marker = {
    schema: 'earthship-retained-multiday-candidate/v2', automatic_actuation: false,
    ...offer, receipt_path: path, receipt_bytes_sha256: pin,
  }
  const write = (name, content) => writeFile(name, content, { mode: 0o600 })
  await write(path, bytes)
  await write(join(forecasts, offer.receipt_id + '.multiday-retention-v2.json'), JSON.stringify(marker))
  await write(join(directory, 'last-result.json'), JSON.stringify(checkpoint))
  return { directory, core, path, write }
}

test('the server projects three bounded labels from exact original bytes and withdraws only the shortfall at its deadline', async t => {
  const { directory, core } = await createOffer(t)
  let clock = nowMs
  const read = createMultidayCutoffReader({ directory, now: () => clock })
  const view = await read(core)
  assert.match(view.nominal.minimumLabel, /^72 h nominal minimum SoC 8\.7% · Sat,? 10:00 PM MDT$/)
  assert.match(view.nominal.firstCutoffLabel, /^First nominal SoC at or below 10% · Sat,? 8:00 PM MDT$/)
  assert.deepEqual(view.horizons.map(row => row.label), ['24 h · <0.01 kWh', '48 h · 1.00 kWh', '72 h · 2.50 kWh'])
  const result = prepareStorageForecast(core, { sharedStateEnabled: true, cutoff: view, nowMs: clock })
  assert.equal(result.nextEvaluationAt, Date.parse(candidateValidUntil))
  assert.equal(result.data.forecast.points.length, 73)
  assert.equal(result.provenance.cutoffEstimate.bundleId, core.forecast.bundle_id)
  assert.equal(result.data.cutoffEstimate.horizons.length, 3)
  assert.deepEqual(result.data.cutoffEstimate.nominal, view.nominal)
  assert.ok(Buffer.byteLength(JSON.stringify(result.data.cutoffEstimate)) < 640)
  clock = Date.parse(candidateValidUntil)
  assert.equal(await read(core), null)
  const expired = prepareStorageForecast(core, { sharedStateEnabled: true, cutoff: view, nowMs: clock })
  assert.equal(expired.data.cutoffEstimate.title, 'Cutoff-aware unmet demand unavailable')
  assert.deepEqual(expired.data.forecast, result.data.forecast)
  assert.equal(expired.data.cutoffEstimate.nominal, undefined)
})

test('a 72-hour minimum above the floor does not create a crossing', async t => {
  const { directory, core } = await createOffer(t, original => {
    Object.assign(original.candidate.horizons[72], { minimum_soc_pct: 29, first_cutoff_at: null })
  })
  const view = await createMultidayCutoffReader({ directory, now: () => nowMs })(core)
  assert.match(view.nominal.minimumLabel, /72 h nominal minimum SoC 29.0%/)
  assert.equal(view.nominal.firstCutoffLabel, null)
})

test('wrong origin, mismatched original input or invalid horizon summaries are withheld', async t => {
  for (const change of [
    (original, checkpoint) => { checkpoint.shared_state.multiday_candidate.origin = '2026-10-31T11:00:00Z' },
    original => { original.candidate.forecast_input_snapshot_id = 'd'.repeat(64) },
    original => { original.candidate.cutoff_unmet_demand.cumulative_modeled_unserved_dc_kwh[72] = 0 },
    original => { original.candidate.horizons[72].first_cutoff_at = null },
    original => { original.candidate.horizons[72].first_cutoff_at = '2026-11-01T05:00:00Z' },
    original => { original.candidate.horizons[72].minimum_at = '2026-11-03T13:00:00Z' },
  ]) {
    const { directory, core } = await createOffer(t, change)
    assert.equal(await createMultidayCutoffReader({ directory, now: () => nowMs })(core), null)
  }
})

test('corruption of a current candidate stays isolated from acquisition of the selected household forecast', async t => {
  const { directory, core, path, write } = await createOffer(t)
  await write(path, '{}')
  const reader = createForecastInputsReader({
    coreReader: { read: async () => core, close() {} },
    supplementReader: { read: async () => ({}), close() {} },
    readMultidayCutoff: createMultidayCutoffReader({ directory, now: () => nowMs }),
  })
  t.after(() => reader.close())
  const result = await reader.read()
  assert.equal(result.core, core)
  assert.equal(result.cutoff, null)
})

test('positive modeled unmet demand remains visible without expanding details', async t => {
  for (const [amount,expected] of [[0.004,'<0.01'],[2.5,'2.50'],[0,null]]) {
    const {directory,core}=await createOffer(t, original => {
      const values=original.candidate.cutoff_unmet_demand.cumulative_modeled_unserved_dc_kwh
      Object.assign(values,{24:0,48:0,72:amount})
      Object.assign(original.candidate.horizons[72],{minimum_soc_pct:10,minimum_at:'2026-11-01T02:00:00Z'})
    })
    const view=await createMultidayCutoffReader({directory,now:()=>nowMs})(core)
    const {data}=prepareStorageForecast(core,{sharedStateEnabled:true,cutoff:view,nowMs})
    assert.match(data.cutoffEstimate.nominal.firstCutoffLabel,/at or below 10%/)
    const title=data.cutoffEstimate.title
    assert.match(title,/Conditional unmet demand/)
    if (expected) assert.ok(title.includes('72 h · '+expected+' kWh'))
    else assert.equal(title,'Conditional unmet demand at inverter input')
    assert.ok(Buffer.byteLength(JSON.stringify(data.cutoffEstimate))<640)
  }
})

test('a different discharge policy cannot be presented as the owner cutoff', async t => {
  const {directory,core}=await createOffer(t, original => {
    original.inputs.cutoff_soc_pct=12
    original.candidate.cutoff_soc_pct=12
    original.candidate.cutoff_unmet_demand.discharge_floor_soc_pct=12
  })
  assert.equal(await createMultidayCutoffReader({directory,now:()=>nowMs})(core),null)
})

test('native lows and first crossings must use selected PV or elapsed load boundaries', async t => {
  for (const damage of ['none', 'hourly', 'foreign', 'unknown', 'off-grid']) {
    const { directory, core } = await createOffer(t, original => {
      const pv = original.inputs.state.forecast.products.find(p => p.target === 'potential_pv')
      const [row] = pv.intervals
      const crossing = '2026-10-31T12:15:00Z'
      const low = '2026-10-31T12:30:00Z'
      pv.intervals.splice(0, 1, { ...row, end: crossing }, { ...row, start: crossing, end: low }, { ...row, start: low })
      original.candidate.pv_product_id = damage === 'foreign' ? 'a'.repeat(64) : pv.product_id
      const summary = original.candidate.horizons[72]
      if (damage !== 'hourly') summary.extrema_grid = damage === 'unknown' ? 'other' : 'pv_and_load_boundaries/v1'
      summary.minimum_at = damage === 'off-grid' ? '2026-10-31T12:29:00Z' : low
      summary.first_cutoff_at = crossing
    })
    const view = await createMultidayCutoffReader({ directory, now: () => nowMs })(core)
    if (damage !== 'none') assert.equal(view, null)
    else {
      assert.match(view.nominal.minimumLabel, /6:30 AM MDT/)
      assert.match(view.nominal.firstCutoffLabel, /6:15 AM MDT/)
    }
  }
})
