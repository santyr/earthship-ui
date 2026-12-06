import { officeHallwayTemperature } from '../../lib/thermal/officeHallwayTemperature.js'
import { num } from '../../lib/openhab/values.js'
import { createHash } from 'node:crypto'
export function zonePresentation(current, auxiliary, nowMs) {
  const room = num(current.AmbientWeatherWS2902A_IndoorSensor_Temperature)
  const evidence = auxiliary.Weather_Temperature_Evidence_JSON
  const bedroom = officeHallwayTemperature(evidence, nowMs)
  const values = [
    ['Hallway', room], ['N.Wall', num(current.AmbientWeatherWS2902A_WH31E_193_Temperature)],
    ['S.Glass', num(auxiliary.Shelly_HT1_Indoor_Temperature)], ['Mushrooms', bedroom, false],
  ]
  const rows = values.map(([label, temp, compare = true]) => {
    const delta = !compare || temp === null || room === null ? null : Math.round((temp - room) * 10) / 10
    return { label, temperatureLabel: temp === null ? '—' : Math.round(temp) + '°', up: delta > 0, down: delta < 0, deltaLabel: delta > 0 ? '▲' : delta < 0 ? '▼' : '—' }
  })
  const record = bedroom === null ? null : JSON.parse(evidence).records.bedroom
  return { rows, nextEvaluationAt: record?.validUntil ?? null, provenance: {
    bedroom: { item: 'Weather_Temperature_Evidence_JSON', sha256: typeof evidence === 'string' && evidence.length <= 8192 ? createHash('sha256').update(evidence).digest('hex') : null, receivedAt: record?.receivedAt ?? null, validUntil: record?.validUntil ?? null },
    southGlass: { item: 'Shelly_HT1_Indoor_Temperature', sourceClock: null },
  } }
}
