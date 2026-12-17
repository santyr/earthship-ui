import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdtemp, writeFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { INDOOR, OUTDOOR } from '../src/lib/charts/temperatureForecast.js'
import { createStationHistoryRecovery } from '../src/server/presentation/stationHistoryRecovery.js'
import { createHistoryReader } from '../src/server/presentation/historyReader.js'

const boundary = Date.parse('2026-12-04T09:05:35Z')
const iso = time => new Date(time).toISOString()
const roleRows = { indoor: INDOOR, outdoor: OUTDOOR }
const epoch = '123e4567-e89b-42d3-a456-426614174000'
async function fixture(t, setup = packet => packet) {
  const directory = await mkdtemp(join(tmpdir(), 'station-history-recovery-'))
  t.after(() => rm(directory, { recursive: true, force: true }))
  const path = join(directory, 'receipt.json')
  const roleQuality = { fully_covered: true, gap_count: 0, receiptVersion: 2, sensorEpoch: epoch, distinctObservedPackets: 1 }
  const definition = (item, value) => ({ originalItem: item, nativeUnit: '°F', sourceClock: 'receivedAt', receiptVersion: 2,
    sensorEpoch: epoch, columns: ['receivedAt', 'storedAt', 'validUntil', 'temperatureF', 'snapshotSha256', 'streamEpoch'],
    points: [[iso(boundary + 10000), iso(boundary + 11000), iso(boundary + 120000), value, '1'.repeat(64), epoch]] })
  const body = setup({ schema: 'earthship-qualified-original-temperature-reconstruction/v1', interval: {
    item: 'Weather_Temperature_Evidence_JSON', start: iso(boundary), end: iso(boundary + 90000), sourceRows: 10,
    sourceSha256: '2'.repeat(64), roles: Object.fromEntries(Object.keys(roleRows).map(role => [role, roleQuality])),
  }, series: { indoor: definition(INDOOR, 64.22), outdoor: definition(OUTDOOR, 29.26) } })
  const raw = JSON.stringify(body)
  await writeFile(path, raw, { mode: 0o600 })
  return { path, digest: createHash('sha256').update(raw).digest('hex') }
}

test('shared registered history uses pinned original receiver points without replacing later scalar data', async t => {
  const recovery = createStationHistoryRecovery(await fixture(t))
  const original = [{ time: boundary - 1000, state: '63.00' }, { time: boundary + 91000, state: '63.50' }]
  let fetches = 0
  const reader = createHistoryReader({ upstream: 'http://example.invalid', items: [INDOOR], now: () => boundary + 120000, recovery,
    fetchImpl: async () => { fetches++; return new Response(JSON.stringify({ data: original })) } })
  t.after(() => { reader.close(); recovery.close() })
  const request = { starttime: iso(boundary - 2000), endtime: iso(boundary + 110000) }
  const [first, second] = await Promise.all([reader.read(INDOOR, request), reader.read(INDOOR, request)])
  assert.equal(fetches, 1)
  assert.equal(first, second)
  assert.deepEqual(first.rows, [original[0], { time: boundary + 10000, state: 64.22, unit: '°F' }, original[1]])
  assert.equal(first.reconstruction.sourceClock, 'receivedAt')
  assert.equal(first.reconstruction.recoveredPoints, 1)
  assert.equal(first.reconstruction.sourceSha256, '2'.repeat(64))
  assert.equal(first.acquiredAt, boundary + 120000)
})

test('a bridge may replace the artificial start hold inside the gap and preserves real competing measurements', async t => {
  const recovery = createStationHistoryRecovery(await fixture(t))
  t.after(() => recovery.close())
  const window = { starttime: iso(boundary + 1000), endtime: iso(boundary + 89000), includeStartState: true }
  const held = { time: boundary + 1000, state: '70' }
  const supplemented = await recovery.supplement(OUTDOOR, window, [held])
  assert.deepEqual(supplemented.rows, [{ time: boundary + 10000, state: 29.26, unit: '°F' }])
  const real = { time: boundary + 30000, state: '31' }
  const original = [held, real]
  assert.deepEqual(await recovery.supplement(OUTDOOR, window, original), { rows: original })
  assert.deepEqual(await recovery.supplement('BTC_USD_Price', window, []), { rows: [] })
})

test('wrong pins and incomplete receipts leave the original history available', async t => {
  const options = await fixture(t, packet => { packet.interval.roles = {}; return packet })
  const original = [{ time: boundary - 1000, state: '63' }]
  const request = { starttime: iso(boundary - 2000), endtime: iso(boundary + 110000) }
  for (const settings of [options, { ...options, digest: '9'.repeat(64) }]) {
    const recovery = createStationHistoryRecovery(settings)
    assert.deepEqual(await recovery.supplement(INDOOR, request, original), { rows: original })
    recovery.close()
  }
})
