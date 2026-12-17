import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { OVERVIEW_CHARGER_CLOCK, OVERVIEW_DC_RECEIPT, readBatteryDcMeasurements } from './overviewBatteryDc.js'
import { readPowerTerminal } from './powerEvidence.js'

const statusItem = 'SchneiderTelemetry_Status'
const chargeCycles = 'BMS_Charge_Cycles'
const discharges = 'BMS_Discharge_Count'
const chargerItem = 'ChargerStatus'
const chargeStateItem = 'SchneiderChargeState'
const chargerColors = new Map([['Float', 'green'], ['Absorption', 'yellow'], ['Bulk', 'blue']])
// These are the four original clocks and inclusive maximum ages in
// hex_schneider_safety. The rule retains ownership of its status and policy.
const statusClocks = [
  ['Schneider_DCData_LastUpdate', 120000], ['Schneider_MPPT60_Fast_LastUpdate', 120000],
  [OVERVIEW_CHARGER_CLOCK, 120000], ['Schneider_ACLoad_LastUpdate', 180000],
]
// The unchanged-value counter channels publish every 60 seconds. This
// display lease allows one missed update, plus one 30-second poll interval.
const counterTtl = 150000
export const SOLAR_BATTERY_DIAGNOSTIC_ITEMS = [OVERVIEW_DC_RECEIPT, chargerItem, chargeStateItem, statusItem, chargeCycles, discharges,
  ...statusClocks.map(([name]) => name)]

export function prepareSolarBatteryDiagnostics(items, nowMs) {
  const sources = {}
  let nextEvaluationAt = Infinity
  function retain(key, source) {
    if (!source) return
    sources[key] = source
    if (source.validUntil > nowMs) nextEvaluationAt = Math.min(nextEvaluationAt, source.validUntil)
  }
  function clock(item, ttl, raw = items[item]?.state) {
    const observedAt = parseSourceTimestamp(raw, nowMs)
    return observedAt === null ? null : { item, observedAt, validUntil: observedAt + ttl }
  }
  function text(item) {
    const value = items[item]?.state
    return typeof value === 'string' && value.length > 0 && value.length <= 128 && !['NULL', 'UNDEF'].includes(value) ? value : null
  }
  function counter(item) {
    const raw = text(item)
    const value = /^\d{1,5}$/.test(raw ?? '') ? Number(raw) : null
    const source = clock(item, counterTtl, items[item]?.lastStateUpdate ?? 'NULL')
    if (value === null || value > 65535 || source === null || source.validUntil <= nowMs) return null
    retain(item, source)
    return value
  }

  const { current, voltage } = readBatteryDcMeasurements(items[OVERVIEW_DC_RECEIPT]?.state, nowMs)
  retain('battery:current', current?.source)
  retain('battery:voltage', voltage?.source)
  const power = readPowerTerminal(items.Power_Evidence_JSON?.state, 'battery.dc_power_w', nowMs)
  if (power) retain('Power_Evidence_JSON:battery.dc_power_w', { item: 'Power_Evidence_JSON', field: 'battery.dc_power_w',
    observedAt: power.observedAt, validUntil: power.validUntil })
  const chargerClock = clock(OVERVIEW_CHARGER_CLOCK, 120001)
  const charger = chargerClock?.validUntil > nowMs ? text(chargerItem) : null
  const chargeState = charger ? text(chargeStateItem) : null
  if (charger) retain(chargerItem, { ...chargerClock, item: chargerItem, clockItem: OVERVIEW_CHARGER_CLOCK })
  if (chargeState) retain(chargeStateItem, { ...chargerClock, item: chargeStateItem, clockItem: OVERVIEW_CHARGER_CLOCK })

  const telemetry = text(statusItem)?.split(',', 1)[0]
  const clocks = statusClocks.map(([item, ttl]) => clock(item, ttl + 1))
  for (const source of clocks) if (source) retain(source.item, source)
  const status = telemetry === 'OK' && clocks.every(source => source?.validUntil > nowMs) ? 'OK'
    : /^STALE:(?:dc|mppt|charger|acload)(?:\|(?:dc|mppt|charger|acload))*$/.test(telemetry ?? '') ? telemetry : null
  const statusAt = parseSourceTimestamp(items[statusItem]?.lastStateUpdate, nowMs)
  if (status && statusAt !== null) sources[statusItem] = { item: statusItem, observedAt: statusAt }
  const charge = counter(chargeCycles), discharge = counter(discharges)
  const volts = voltage?.value
  const amps = current?.value

  return { data: {
    bankVoltage: { label: voltage ? `${volts.toFixed(2)} V` : '—',
      color: !voltage ? 'gray' : volts < 47 ? 'red' : volts < 49.5 || volts > 57.6 ? 'orange' : 'green',
      detail: power ? `Power ${power.watts} W` : null },
    batteryCurrent: { label: current ? `${amps.toFixed(1)} A` : '—',
      color: !current || amps === 0 ? 'gray' : amps > 0 ? 'green' : 'orange',
      detail: !current ? null : amps === 0 ? 'Idle' : amps > 0 ? 'Charging' : 'Discharging' },
    charger: { label: charger ?? '—', color: chargerColors.get(charger) ?? 'gray', detail: chargeState },
    telemetry: { label: status ?? '—', color: status === 'OK' ? 'green' : status ? 'white' : 'gray',
      background: status && status !== 'OK' ? '#8B0000' : null, detail: null },
    cycleCount: { label: charge === null ? '—' : `${charge} chg · ${discharge ?? '—'} dis`, color: 'blue', detail: 'Lifetime · charge / discharge' },
  }, sources, nextEvaluationAt }
}
