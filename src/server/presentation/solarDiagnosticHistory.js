import { createHash } from 'node:crypto'
import { historyRetryDelay } from './historyReader.js'
import { SOLAR_NATIVE_TELEMETRY_TITLES } from './solarNativeTelemetry.js'
import { prepareSolarDiagnosticTrend, solarDiagnosticHistoryWindow,
  SOLAR_DIAGNOSTIC_TREND_ITEMS, SOLAR_DIAGNOSTIC_TREND_TITLES } from './solarDiagnosticTrends.js'

export const SOLAR_DIAGNOSTIC_CHART = 'solar-diagnostics'
const batteryTrendLabels = new Map([['BMS_SOC', 'soc'], ['BMS_Temperature', 'temperature'], ['BMS_Capacity_Remaining_Ah', 'capacity']])
const nativeTrendLabels = new Map([['MPPT60_PV_Power', 'pvPower'], ['MPPT60_DC_OutputPower', 'mpptOutput'], ['ConextGateway_ACPowerValue', 'acLoad'],
  ['DCData_Voltage', 'bankVoltage'], ['DCData_Current', 'batteryCurrent']])
const standaloneNativeLabels = Object.entries(SOLAR_NATIVE_TELEMETRY_TITLES).filter(([key]) => ![...nativeTrendLabels.values()].includes(key))

// One on-demand batch and eight bounded projections for all Solar viewers.
// The existing household history reader owns raw rows and concurrency.
export function createSolarDiagnosticHistory({ reader, readBattery, readTelemetry, now = Date.now }) {
  const entries = new Map()
  let pending = null, retryAt = -Infinity, closed = false

  function refresh(at) {
    if (pending || at < retryAt) return
    const window = solarDiagnosticHistoryWindow(at)
    retryAt = at + 285000
    pending = Promise.resolve().then(async () => {
      for (const item of SOLAR_DIAGNOSTIC_TREND_ITEMS) {
        if (closed) break
        try {
          const result = await reader.read(item, window)
          if (closed) break
          const prepared = prepareSolarDiagnosticTrend(item, result, now())
          if (prepared) entries.set(item, prepared)
          else entries.delete(item)
        } catch (error) {
          retryAt = Math.min(retryAt, now() + historyRetryDelay(error))
        }
      }
    }).finally(() => { pending = null })
  }

  return {
    async readWithLease({ chart, hours, width }) {
      if (closed || chart !== SOLAR_DIAGNOSTIC_CHART || hours !== 24 || !Number.isInteger(width) || width < 1 || width > 2048) {
        throw Error('Invalid Solar diagnostics history request')
      }
      const at = now()
      refresh(at)
      const sources = {}
      let deadline = at + 5000
      const snapshot = readBattery?.()
      const battery = snapshot?.validUntil > at ? snapshot.data : null
      if (battery) deadline = Math.min(deadline, snapshot.validUntil)
      const native = readTelemetry?.()
      const telemetry = native?.validUntil > at ? native.data : null
      if (telemetry) deadline = Math.min(deadline, native.validUntil)
      const cards = SOLAR_DIAGNOSTIC_TREND_ITEMS.map(item => {
        const value = entries.get(item)
        const ready = value && value.provenance.validUntil > at
        if (ready) {
          sources[item] = value.provenance
          deadline = Math.min(deadline, value.provenance.validUntil)
        } else entries.delete(item)
        return { item, title: SOLAR_DIAGNOSTIC_TREND_TITLES[item], trend: ready ? value.data : null,
          measurement: battery?.[batteryTrendLabels.get(item)] ?? telemetry?.[nativeTrendLabels.get(item)] ?? null,
          statusLabel: ready ? null : pending ? 'Loading history…' : 'History unavailable' }
      })
      const data = { state: Object.keys(sources).length ? 'ready' : 'empty', cards, batteryHealth: battery?.health ?? null,
        telemetry: telemetry ? standaloneNativeLabels.map(([key, title]) => ({ title, ...telemetry[key] })) : [] }
      const wire = JSON.stringify({ schema: 'earthship-solar-history/v1', chart, hours, width,
        displayId: createHash('sha256').update(JSON.stringify(data)).digest('hex'),
        generatedAt: new Date(at).toISOString(), validUntil: new Date(deadline).toISOString(),
        provenance: { sources, battery: battery ? snapshot.provenance ?? null : null,
          telemetry: telemetry ? native.provenance : null }, data })
      if (Buffer.byteLength(wire) > 32768) throw Error('Solar diagnostics history exceeds byte bound')
      return { wire, leaseMs: deadline - at }
    },
    close() { closed = true; entries.clear() },
    get statistics() { return { active: Number(Boolean(pending)), entries: entries.size } },
  }
}
