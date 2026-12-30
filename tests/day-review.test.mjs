import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { dayReview } from '../src/server/presentation/dayReview.js'
import { prepareSolarOutlook } from '../src/server/presentation/solarOutlook.js'
import { solarIssue } from './fixtures/solar-issue.mjs'

function pack(value) {
  const digest = createHash('sha256').update(JSON.stringify(value)).digest('hex')
  return JSON.stringify({...value, view_sha256: digest})
}
const now = Date.parse('2026-12-30T16:02:00Z')

function fixture() {
  const pin = 'e'.repeat(64)
  return { schema:'earthship-household-day-review/v1', origin:'2026-12-29T16:00:15Z',
    start:'2026-12-29T21:00:15Z', end:'2026-12-29T22:00:15Z', as_of:'2026-12-30T16:01:00Z',
    confirmed_at:'2026-12-29T16:01:01Z',valid_until:'2026-12-29T16:15:15Z', comparison_issued:false,
    state_id:pin, bundle_id:pin, scenario_id:'baseline', decision_id:pin, review_id:pin, checkpoint:pin,
    confirmed_state_id:pin, confirmation:pin, covered_ac_seconds:3500,
    hold:{
      air:{ forecast:75, actual:72, error:3, source_id:pin, status:'exposure_unresolved' },
      ac:{ forecast:0.46, actual:null, error:null, source_id:null, status:'unqualified' },
      soc:{ forecast:89, actual:null, error:null, source_id:null, status:'missing' },
    },
    delivered:null, response:null, alternative_outcome:null, training_allowed:false, automatic_actuation:false }
}

test('an expired, explicitly dated reconstruction can accompany an unrelated current baseline', async () => {
  const last = await dayReview(pack(fixture()), now)
  const view = prepareSolarOutlook(solarIssue(), { nowMs: now, yesterday: last })
  assert.equal(view.data.previous.rows[0].actual,'72.0 °F')
  assert.match(view.data.previous.basis,/reconstructed/)
  assert.equal(view.data.previous.rows[1].actual,'Unavailable')
  assert.equal(view.provenance.historical.reviewId, last.reviewId)
  assert.notEqual(view.provenance.bundleId, last.bundleId)
  assert.equal(view.validUntil, prepareSolarOutlook(solarIssue(),{nowMs:now}).validUntil)
  assert.equal(await dayReview(pack(fixture()),last.until),null)
  assert.equal(await dayReview(pack(fixture()),now-60001),null)
  assert.equal(prepareSolarOutlook(null,{nowMs:now,yesterday:last}),null)
})

test('a partial hour, impossible assessment, altered error or advocacy cannot enter a historical score',async () => {
  for (const change of [
    r=>{ r.hold.ac = {...r.hold.air} },
    r=>{ r.hold.air.error = -3 },
    r=>{ r.alternative_outcome = true },
    r=>{ r.origin = r.confirmed_at },
    r=>{ r.response = 'routine_confirmed' },
    r=>{ r.training_allowed = true },
    r=>{ r.automatic_actuation = true },
  ]) {
    const v=fixture()
    change(v)
    assert.equal(await dayReview(pack(v),now),null)
  }
  assert.equal(await dayReview(pack(fixture()).replace('"forecast":75','"forecast":76'),now),null)
})

test('automatic history requires both local confirmations and a comparison actually issued', async t => {
  const { mkdir, writeFile, mkdtemp, rm } = await import('node:fs/promises')
  const { tmpdir } = await import('node:os')
  const { join } = await import('node:path')
  const { createSharedStateReader } = await import('../src/server/presentation/sharedStateReader.js')
  const base = await mkdtemp(join(tmpdir(), 'review-'))
  t.after(() => rm(base, { recursive: true, force: true }))
  const markerDir = join(base, 'shared-state', 'state-emissions')
  await mkdir(markerDir, { mode: 0o700, recursive: true })
  await mkdir(join(base, 'calibrated-energy'), { mode: 0o700 })
  const path = join(base,'shared-state','current.json')
  const reviewPath = join(base,'calibrated-energy','last-shared-day-review.json')
  const reader = createSharedStateReader({ path, now: () => now })
  const r = { ...fixture(), comparison_issued: true, confirmed_state_id: 'f'.repeat(64) }
  async function marker(state, issued, at) {
    const body = { schema:'earthship-confirmed-shared-state/v1', state_id:state, root_readback_verified:true,
      issued, automatic_actuation:false, root_published_at:at, confirmed_at:at, bundle_id:r.bundle_id }
    const id = createHash('sha256').update(JSON.stringify(body)).digest('hex')
    await writeFile(join(markerDir, state + '.json'), JSON.stringify({ ...body, confirmation_id:id }), { mode:0o600 })
    return id
  }
  r.confirmation = await marker(r.confirmed_state_id,true,r.as_of)
  await writeFile(reviewPath,pack(r),{mode:0o600})
  assert.equal(await reader.readDayReview(), null)
  await marker(r.state_id,true,r.confirmed_at)
  assert.equal((await reader.readDayReview()).reviewId,r.review_id)
  await marker(r.confirmed_state_id,false,r.as_of)
  assert.equal(await reader.readDayReview(), null)
  await marker(r.confirmed_state_id,true,r.as_of)
  await writeFile(reviewPath,pack({ ...r, comparison_issued:false }),{mode:0o600})
  assert.equal(await reader.readDayReview(), null)
  await writeFile(reviewPath,pack(r),{mode:0o600})
  reader.close()
  assert.equal(await reader.readDayReview(), null)
})
