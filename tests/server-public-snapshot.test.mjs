import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { parseHouseholdState } from '../src/lib/household/state.js'

const fixture = async name => readFile(new URL('./fixtures/shared-state' + name + '.json', import.meta.url), 'utf8')
const original = JSON.parse(await fixture(''))
const key = 'storage/main/battery/soc'
const at = original.snapshot.known_at
const declared = { status: 'declared', epoch_id: 'bank_1', nominal_bank_kwh: 20.48,
  source_ref: 'a'.repeat(64), available_at: at }

// Recompute both identities so malformed metadata is rejected on its own merits.
async function parse(change) {
  const state = structuredClone(original)
  change(state.snapshot)
  for (const [object, name] of [[state.snapshot, 'snapshot_id'], [state, 'state_id']]) {
    delete object[name]
    object[name] = createHash('sha256').update(JSON.stringify(object)).digest('hex')
  }
  return parseHouseholdState(JSON.stringify(state))
}

test('original publisher bytes remain readable across snapshot and forecast versions', async () => {
  for (const name of ['', '-forecast', '-full-forecast', '-weather-forecast', '-multiday', '-fitted-weather', '-fitted-weather-compact']) {
    assert.ok(await parseHouseholdState(await fixture(name)), name)
  }
})

test('declared and explicitly unavailable banks are distinct from invalid context', async () => {
  const bank = value => parse(s => { s.operating_context.bank_configuration = value })
  assert.ok(await bank(declared))
  assert.ok(await bank({ status: 'unavailable', reason: 'not_declared' }))
  for (const bad of [{ extra: true }, { nominal_bank_kwh: 0 }, { source_ref: 'missing' },
    { available_at: at.replace(/(?:Z|[+]00:00)$/, '.000001Z') }, { epoch_id: {} }]) {
    assert.equal(await bank({ ...declared, ...bad }), null)
  }
  assert.equal(await bank({ status: 'unavailable', reason: {} }), null)
  assert.equal(await parse(s => { s.operating_context.original_snapshot_id = 'unknown' }), null)
})

test('closed group metadata retains unavailable fields and rejects unbounded or unrelated entries', async () => {
  function setup(s) {
    s.temporal_policy.groups.storage = { required_fields: [key], max_skew_seconds: 15 }
    s.completeness.storage = { available: false, reason: 'required_source_unavailable_or_skewed' }
  }
  assert.ok(await parse(setup))
  for (const change of [
    s => { s.temporal_policy.groups.storage.required_fields.push(key) },
    s => { s.temporal_policy.groups.storage.max_skew_seconds = -1 },
    s => { s.temporal_policy.groups.storage.extra = {} },
    s => { s.completeness.storage.extra = {} },
    s => { s.completeness.storage = { available: true, reason: null } },
    s => { s.completeness.unrelated = {} },
    s => { s.fields = [] },
    s => { s.config_revision = {} },
  ]) assert.equal(await parse(s => { setup(s); change(s) }), null)
})

test('typed fields preserve microsecond availability and skew boundaries', async () => {
  const other = 'storage/second/battery/soc'
  const field = { key, value: 90, kind: 'measurement', unit: 'percent', temporal_kind: 'point',
    observed_at: at, received_at: at, available_at: at, last_changed_at: null,
    interval_start: null, interval_end: null, valid_until: '2026-10-31T12:01:00Z',
    source_ref: 'a'.repeat(64), source_id: 'sensor', source_epoch: 'one', hardware_epoch: null,
    mapping_epoch: null, producer_id: 'fixture', dependencies: [], status: 'available', reason: null,
    uncertainty: null, value_type: 'number', max_age_seconds: 60, transform_version: 'v1' }
  function pair(patch, available = true) {
    return parse(s => {
      s.fields[key] = field
      s.fields[other] = { ...field, key: other, observed_at: '2026-10-31T11:59:59Z', ...patch }
      s.temporal_policy.groups.storage = { required_fields: [key, other], max_skew_seconds: 1 }
      s.completeness.storage = { available, reason: available ? null : 'required_source_unavailable_or_skewed' }
    })
  }
  assert.ok(await pair({}))
  const outside = { observed_at: '2026-10-31T11:59:58.999999Z' }
  assert.ok(await pair(outside, false))
  for (const patch of [outside, { available_at: '2026-10-31T12:00:00.000001Z' },
    { last_changed_at: at }, { interval_start: {} }, { unit: 'Watt' }, { source_epoch: null },
    { dependencies: [{}] }, { dependencies: Array(65).fill('a'.repeat(64)) },
    { valid_until: at }, { kind: 'derived_estimate' }]) assert.equal(await pair(patch), null)
})
