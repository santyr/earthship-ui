import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createStationProducer } from '../src/server/presentation/stationProducer.js'
import { frontHouseTemperaturePresentation } from '../src/server/presentation/frontHouseTemperature.js'

const now = Date.parse('2026-12-05T21:00:00Z')
const reading = { state: '7.6 °C', acquiredAt: now - 1000 }
const receipt = { state: '2026-12-05T13:55:15.439-0700', acquiredAt: now - 2000 }

test('front temperature keeps the original per-reading source clock', () => {
  const result = frontHouseTemperaturePresentation(reading, receipt, now)
  assert.equal(result.data.temperatureLabel, '45.7 °F')
  assert.equal(result.provenance.deviceId, 't-echo-1')
  assert.equal(result.provenance.sampledAt, '2026-12-05T20:55:15.439Z')
  assert.equal(result.provenance.sourceValidUntil, '2026-12-05T21:30:15.439Z')
  assert.equal(result.validUntil, '2026-12-05T21:00:28.000Z')
})

test('invalid, future and expired temperature receipts remain unavailable', () => {
  assert.equal(frontHouseTemperaturePresentation({ ...reading, state: '7.6 °F' }, receipt, now), null)
  assert.equal(frontHouseTemperaturePresentation({ ...reading, state: '90 °C' }, receipt, now), null)
  assert.equal(frontHouseTemperaturePresentation(reading, { ...receipt, state: '2026-12-05T21:01:00Z' }, now), null)
  assert.equal(frontHouseTemperaturePresentation(reading, { ...receipt, state: '2026-12-05T20:25:00Z' }, now), null)
  assert.equal(frontHouseTemperaturePresentation({ ...reading, acquiredAt: now - 30_000 }, receipt, now), null)
  const finalSecond = frontHouseTemperaturePresentation(reading, { ...receipt, state: '2026-12-05T20:25:01Z' }, now)
  assert.equal(finalSecond.validUntil, '2026-12-05T21:00:01.000Z')
})

test('the front temperature publishes even if the main station is unavailable', async () => {
  const published = new Map()
  const station = createStationProducer({
    now: () => now,
    reader: { read: async name => {
      if (name === 'Earthship_Temperature') return reading
      if (name === 'Earthship_Techo_TemperatureSeen') return receipt
      throw new Error('station down')
    } },
    snapshots: {
      begin: () => 1,
      publish: (scope, payload) => published.set(scope, payload),
      unavailable: (scope) => published.set(scope, null),
    },
  })
  try {
    await station.start()
    assert.equal(published.get('front-house-temperature').data.temperatureLabel, '45.7 °F')
    assert.equal(published.get('station-status'), null)
  } finally {
    station.close()
  }
})
