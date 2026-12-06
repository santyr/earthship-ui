import { fmt } from '../../lib/openhab/values.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { readPowerTerminal } from './powerEvidence.js'
import { OVERVIEW_DC_RECEIPT, OVERVIEW_DC_RECEIPT_LIMIT } from './overviewBatteryDc.js'
import { prepareSolarBatteryDiagnostics, SOLAR_BATTERY_DIAGNOSTIC_ITEMS } from './solarBatteryDiagnostics.js'

// These raw registers remain observable even when the scaled OpenHAB labels
// post on change only. The installed MPPT scaler supplies their unit factors.
const mppt = Object.freeze({
  inputVoltage: ['MPPT60_Native_PV_Voltage_mV', 'V'],
  inputCurrent: ['MPPT60_Native_PV_Current_mA', 'A'],
  outputVoltage: ['MPPT60_Native_DC_OutputVoltage_mV', 'V'],
  outputCurrent: ['MPPT60_Native_DC_OutputCurrent_mA', 'A'],
  hour: ['MPPT60_Native_EnergyFromPV_ThisHour_Wh', 'kWh'],
  day: ['MPPT60_Native_EnergyFromPV_Today_Wh', 'kWh'],
  week: ['MPPT60_Native_EnergyFromPV_ThisWeek_Wh', 'kWh'],
  month: ['MPPT60_Native_EnergyFromPV_ThisMonth_Wh', 'kWh'],
  year: ['MPPT60_Native_EnergyFromPV_ThisYear_Wh', 'kWh'],
  lifetime: ['MPPT60_Native_EnergyFromPV_Lifetime_Wh', 'kWh'],
  outputDay: ['MPPT60_Native_EnergyToBatteryToday_Wh', 'kWh'],
  outputWeek: ['MPPT60_Native_EnergyToBatteryThisWeek_Wh', 'kWh'],
  outputLifetime: ['MPPT60_Native_EnergyToBatteryLifetime_Wh', 'kWh'],
})
const inverter = Object.freeze({
  current: ['ConextGateway_ACTotalCurrentValue', 'A', 2],
  frequency: ['ConextGateway_ACFrequencyValue', 'Hz', 1],
  aVolts: ['ConextGateway_AcPhaseA_Acvoltageton', 'V', 1],
  aAmps: ['ConextGateway_AcPhaseA_Acphasecurrent', 'A', 1],
  bVolts: ['ConextGateway_AcPhaseB_Acvoltageton', 'V', 1],
  bAmps: ['ConextGateway_AcPhaseB_Acphasecurrent', 'A', 1],
  transformer: ['ConextGateway_TransformerTemperature', '°F', 1],
  cabinet: ['ConextGateway_CabinetTemperature', '°F', 1],
  heatsink: ['ConextGateway_HeatSinkTemperature', '°F', 1],
})
export const SOLAR_NATIVE_TELEMETRY_ITEMS = Object.freeze([
  'Power_Evidence_JSON', 'Inverter_AC_Evidence_JSON', ...Object.values(mppt).map(([item]) => item), ...Object.values(inverter).map(([item]) => item),
  ...SOLAR_BATTERY_DIAGNOSTIC_ITEMS,
])
export const SOLAR_NATIVE_TELEMETRY_TITLES = Object.freeze({
  pvPower: 'PV Power', pvInput: 'PV Input', mpptOutput: 'MPPT Output', pvToday: 'PV Today', pvWeek: 'PV Week',
  outputToday: 'To Battery Today', lifetime: 'Lifetime', acLoad: 'AC Load', phaseA: 'Phase A', phaseB: 'Phase B',
  inverterTemperature: 'Inverter Temps',
  bankVoltage: 'Bank Voltage', batteryCurrent: 'Battery Current', charger: 'Charger', telemetry: 'Telemetry', cycleCount: 'Cycle Count',
})
const quantity = /^([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?)\s+(\S+)$/i

function labels(...parts) { return parts.some(text => text !== '—') ? parts.join(' · ') : null }
function pvColor(watts) {
  if (watts === null || watts < 50) return 'gray'
  if (watts < 400) return 'yellow'
  return watts < 1000 ? 'orange' : 'deeporange'
}
function phaseColor(value) {
  if (value == null) return 'gray'
  if (value < 114 || value > 126) return 'red'
  return value < 117 || value > 123 ? 'orange' : 'blue'
}

export function prepareSolarNativeTelemetry(items, nowMs, station = null) {
  const sources = {}
  let nextEvaluationAt = Infinity
  function register(item, observedAt, validUntil, field = null) {
    sources[item + (field ? ':' + field : '')] = { item, observedAt, validUntil, ...(field ? { field } : {}) }
    nextEvaluationAt = Math.min(nextEvaluationAt, validUntil)
  }
  function source(item, ttl) {
    const row = items[item]
    const observedAt = parseSourceTimestamp(row?.lastStateUpdate, nowMs)
    return observedAt !== null && nowMs < observedAt + ttl && typeof row.state === 'string' && row.state.length <= 128
      ? { state: row.state.trim(), observedAt, validUntil: observedAt + ttl } : null
  }
  function mpptQuantity(key) {
    const [item, unit] = mppt[key]
    const point = source(item, 120000)
    const raw = /^[+-]?\d+$/.test(point?.state ?? '') ? Number(point.state) : NaN
    if (!Number.isSafeInteger(raw) || raw < -2147483647 || raw > 4294967294 || (unit === 'kWh' && raw < 0)) return { value: null, label: '—' }
    register(item, point.observedAt, point.validUntil)
    return { value: raw / 1000, label: fmt(raw / 1000, ` ${unit}`) }
  }
  function inverterQuantity(key) {
    const [item, unit, digits] = inverter[key]
    const point = source(item, 30000)
    const match = quantity.exec(point?.state ?? '')
    const value = match?.[2] === unit ? Number(match[1]) : NaN
    if (!Number.isFinite(value) || Math.abs(value) > 1000000) return { value: null, label: '—' }
    register(item, point.observedAt, point.validUntil)
    return { value, label: fmt(value, ` ${unit}`, digits) }
  }
  function watts(item, field) {
    const point = readPowerTerminal(items[item]?.state, field, nowMs)
    if (!point) return null
    register(item, point.observedAt, point.validUntil, field)
    return point.watts
  }
  function phase(voltsKey, ampsKey) {
    const volts = inverterQuantity(voltsKey), amps = inverterQuantity(ampsKey)
    return { label: volts.label, detail: amps.label, color: phaseColor(volts.value) }
  }
  const pv = watts('Power_Evidence_JSON', 'pv.input_power_w')
  const output = watts('Power_Evidence_JSON', 'pv.output_power_w')
  const ac = watts('Inverter_AC_Evidence_JSON', 'inverter.ac_output_w')
  const inputVoltage = mpptQuantity('inputVoltage'), transformer = inverterQuantity('transformer')
  const inverterTempColor = transformer.value === null ? 'gray' : transformer.value >= 130 ? 'red' : transformer.value >= 110 ? 'orange' : 'green'
  const battery = prepareSolarBatteryDiagnostics(items, nowMs)
  return { data: {
    pvPower: { label: fmt(pv, ' W'), color: pvColor(pv),
      detail: labels(station?.irradianceLabel ? `Irradiance ${station.irradianceLabel}` : '—', station?.skyLabel ?? '—') },
    pvInput: { label: inputVoltage.label, detail: mpptQuantity('inputCurrent').label, color: inputVoltage.value > 60 ? 'green' : 'gray' },
    mpptOutput: { label: fmt(output, ' W'), detail: labels(mpptQuantity('outputVoltage').label, mpptQuantity('outputCurrent').label),
      color: output >= 25 ? 'green' : 'gray' },
    pvToday: { label: mpptQuantity('day').label, detail: `This hour ${mpptQuantity('hour').label}`, color: 'green' },
    pvWeek: { label: mpptQuantity('week').label, detail: `Month ${mpptQuantity('month').label} · Year ${mpptQuantity('year').label}`, color: 'green' },
    outputToday: { label: mpptQuantity('outputDay').label, detail: `Week ${mpptQuantity('outputWeek').label}`, color: 'teal' },
    lifetime: { label: mpptQuantity('lifetime').label, detail: `To battery ${mpptQuantity('outputLifetime').label}`, color: 'blue' },
    acLoad: { label: fmt(ac, ' W'), detail: labels(inverterQuantity('current').label, inverterQuantity('frequency').label),
      color: ac === null ? 'gray' : ac >= 2000 ? 'red' : ac >= 1000 ? 'orange' : 'green' },
    phaseA: phase('aVolts', 'aAmps'), phaseB: phase('bVolts', 'bAmps'),
    inverterTemperature: { label: transformer.label, detail: `Cabinet ${inverterQuantity('cabinet').label} · Heatsink ${inverterQuantity('heatsink').label}`,
      color: inverterTempColor },
    ...battery.data,
  }, nextEvaluationAt: Math.min(nextEvaluationAt, battery.nextEvaluationAt),
  provenance: { sources: { ...sources, ...battery.sources }, station: station?.provenance ?? null } }
}

// Reuse the existing station presentation. This only selects its already
// formatted sky and irradiance, and retains the station's own deadline.
export function solarStationDetail(snapshot) {
  if (snapshot?.status !== 'available') return null
  const sky = snapshot.data?.mainUiConditions?.conditions?.find(card => card.title === 'Sky')
  if (!sky) return null
  const irradianceLabel = sky.subtitle?.startsWith('Solar ') ? sky.subtitle.slice(6) : null
  const skyLabel = sky.label === 'Unavailable' ? null : sky.label
  const validUntil = Date.parse(snapshot.validUntil)
  if ((!irradianceLabel && !skyLabel) || !Number.isFinite(validUntil)) return null
  const { item, reportSha256, generatedAt, lastReceivedAt, skyEvaluatedAt, skySourceValidUntil } = snapshot.provenance ?? {}
  return { irradianceLabel, skyLabel, validUntil,
    provenance: { item, reportSha256, generatedAt, lastReceivedAt, skyEvaluatedAt, skySourceValidUntil, validUntil } }
}

export function createSolarNativeTelemetryOwner({ reader, readStation, now = Date.now }) {
  const rows = new Map()
  let active = null, prepared = null, refreshAt = -Infinity, closed = false

  function refresh(at) {
    if (active || at < refreshAt) return
    refreshAt = at + 5000
    active = Promise.resolve().then(async () => {
      for (let index = 0; index < SOLAR_NATIVE_TELEMETRY_ITEMS.length; index += 2) {
        if (closed) return
        const pair = SOLAR_NATIVE_TELEMETRY_ITEMS.slice(index, index + 2)
        const outcomes = await Promise.allSettled(pair.map(name => Promise.resolve().then(() => reader.read(name))))
        if (closed) return
        const checkedAt = now()
        for (const [offset, outcome] of outcomes.entries()) {
          if (outcome.status !== 'fulfilled') continue
          const value = outcome.value, name = pair[offset]
          const maxBytes = name === OVERVIEW_DC_RECEIPT ? OVERVIEW_DC_RECEIPT_LIMIT : name.endsWith('_JSON') ? 4096 : 128
          if (value?.name !== name || typeof value.state !== 'string' || Buffer.byteLength(value.state) > maxBytes ||
              !Number.isSafeInteger(value.acquiredAt) || value.acquiredAt > checkedAt || checkedAt >= value.acquiredAt + 15000) continue
          rows.set(name, value)
        }
        prepared = null
      }
    }).finally(() => { active = null })
  }

  return {
    read() {
      if (closed) return null
      const at = now()
      refresh(at)
      const candidate = readStation?.()
      const station = candidate?.validUntil > at ? candidate : null
      if (prepared?.validUntil > at && prepared.station === station) return prepared
      const items = {};
      // The chart endpoint adds its own short response lease. The memo
      // expires only when a source or its acquisition lease expires.
      let transportDeadline = Infinity
      for (const [name, value] of rows) {
        const expiry = value.acquiredAt + 15000
        if (expiry <= at) { rows.delete(name); continue }
        items[name] = value
        transportDeadline = Math.min(transportDeadline, expiry)
      }
      const result = prepareSolarNativeTelemetry(items, at, station)
      prepared = { data: result.data, provenance: result.provenance, station,
        validUntil: Math.min(transportDeadline, result.nextEvaluationAt, station?.validUntil ?? Infinity) }
      return prepared
    },
    close() { closed = true; rows.clear(); prepared = null },
    get statistics() { return { active: Number(Boolean(active)), entries: rows.size } },
  }
}
