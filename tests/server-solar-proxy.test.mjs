import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mainUiStationConditions } from '../src/server/presentation/mainUiStationConditions.js'
import { prepareOverviewSolar } from '../src/server/presentation/overviewSolar.js'
import { prepareSolarNativeTelemetry, solarStationDetail } from '../src/server/presentation/solarNativeTelemetry.js'

const now = Date.parse('2026-12-29T17:00:00Z')
const item = 'AmbientWeatherWS2902A_SolarRadiation'
const iso = t => new Date(t).toISOString()

function stationView(value) {
  const station = { current: { [item]: value }, outdoor: { status: 'fresh' }, rain: { rate: 0, day: 0.13 } }
  const options = { auxiliary: { SkyCondition: 'CLEAR', SkyCondition_LastEval: iso(now - 1000) },
    nowMs: now, pressure: { label: 'Pressure', value: 30 }, pressureStatus: {}, compass: {} }
  const { data } = mainUiStationConditions(station, options)
  const sky = data.conditions.find(card => card.title === 'Sky')
  const detail = solarStationDetail({ status: 'available', validUntil: iso(now + 3000), data: { mainUiConditions: data } })
  return { sky, detail, rain: data.windRain.find(card => card.title === 'Rain Today'),
    pv: prepareSolarNativeTelemetry({}, now, detail).data.pvPower }
}

test('station sky and PV details identify the station light proxy without changing rain or sky', () => {
  const { sky, detail, rain, pv } = stationView(235.3)
  assert.equal(sky.subtitle, 'Solar proxy 235 W/m²')
  assert.equal(detail.irradianceLabel, 'proxy 235 W/m²')
  assert.equal(detail.validUntil, now + 3000)
  assert.equal(pv.detail, 'Irradiance proxy 235 W/m² · Clear')
  assert.equal(rain.label, '0.13″')
})

test('the solar overview preserves proxy units, receipt time, the earlier deadline and real zero', () => {
  for (const value of [0, 235.3]) {
    const reading = { value, fresh: true, receivedAt: now - 1000, expiresAt: now + 2500 }
    const station = { status: 'available', validUntil: iso(now + 3000), source: { readings: { [item]: reading } } }
    const solar = prepareOverviewSolar(null, station, null, now)
    assert.equal(solar.data.irradianceLabel, value.toFixed(1) + ' W/m² (proxy)')
    assert.deepEqual(solar.provenance.irradiance, { item, source: 'WeatherStation_Quality_JSON',
      observedAt: reading.receivedAt, validUntil: reading.expiresAt })
    assert.equal(solar.nextEvaluationAt, reading.expiresAt)
    assert.equal(prepareOverviewSolar(null, station, null, reading.expiresAt).data.irradianceLabel, '—')
    assert.equal(prepareOverviewSolar(null, { ...station, status: 'unavailable' }, null, now).provenance.irradiance, null)
  }
})

test('missing station light is never a measured zero or a proxy label on its own', () => {
  assert.equal(stationView(null).sky.subtitle, null)
  assert.equal(stationView(null).detail.irradianceLabel, null)
  assert.doesNotMatch(stationView(null).pv.detail, /proxy|W\/m²/)
  assert.equal(stationView(0).sky.subtitle, 'Solar proxy 0 W/m²')
})
