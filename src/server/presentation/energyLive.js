import { createHash } from 'node:crypto'
import { freshCurrentSoc } from '../../lib/battery/currentSoc.js'
import { atomicSocFreshness } from '../../lib/alerts/atomicSoc.js'
import { freshBmsAuxReadings } from '../../lib/battery/auxTemperature.js'
import { bmsHealthPresentation, normalizedComms } from '../../lib/alerts/batteryHealth.js'
import { num, fmt, socBands } from '../../lib/openhab/values.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { measuredSocLabel, prepareBatteryRuntime } from './batteryRuntime.js'
export const ENERGY_LIVE_ADDITIONAL_ITEMS = ['BMS_Runtime_Basis', 'BMS_Aux_Evidence_JSON', 'BMS_Charge_Cycles', 'BMS_Capacity_Remaining_Ah', 'BMS_SOC_LastUpdate']

function solarTemperatureColor(value) {
  if (value == null) return 'gray'
  if (value >= 113 || value <= 35.6) return 'red'
  if (value >= 104) return 'orange'
  return value <= 41 ? 'lightblue' : 'green'
}
export function prepareEnergyLive(items, nowMs, runtime = prepareBatteryRuntime(items, nowMs)) {
  const soc = freshCurrentSoc(items, nowMs), receipt = soc === null ? null : atomicSocFreshness(items.BMS_SOC_Evidence_JSON, nowMs)
  const { temperature, capacity } = freshBmsAuxReadings(items.BMS_Aux_Evidence_JSON, nowMs)
  const auxSha256 = temperature || capacity ? createHash('sha256').update(items.BMS_Aux_Evidence_JSON).digest('hex') : null
  const pv = num(items.MPPT60_EnergyFromPV_Today)
  const health = bmsHealthPresentation(items.BMS_Comms_Status, items.BMS_DevicePresent)
  const solarSocClock = parseSourceTimestamp(items.BMS_SOC_LastUpdate, nowMs)
  const solarSocMinutes = solarSocClock === null ? null : Math.floor((nowMs - solarSocClock) / 60000)
  const comms = normalizedComms(items.BMS_Comms_Status)
  const healthColor = health.state === 'ok' ? 'green' : comms ? 'white' : 'gray'
  const solarBatteryNextEvaluationAt = Math.min(receipt?.validUntil ?? Infinity,
    temperature?.validUntil ?? Infinity, temperature?.publicationDeadline ?? Infinity,
    capacity?.validUntil ?? Infinity, capacity?.publicationDeadline ?? Infinity,
    solarSocClock === null ? Infinity : solarSocClock + (solarSocMinutes + 1) * 60000)
  return { data: { socLabel: measuredSocLabel(soc), socColor: socBands(soc),
    runtimeLabel: runtime.emptyLabel, basisLabel: runtime.basisLabel,
    pvTodayLabel: pv === null ? '—' : pv.toFixed(1), temperatureLabel: fmt(temperature?.fahrenheit ?? null, '°'),
    cyclesLabel: fmt(items.BMS_Charge_Cycles), capacityLabel: fmt(items.BMS_Capacity_Remaining_Ah, ' Ah', 1), health },
    solarBattery: {
      soc: { label: measuredSocLabel(soc, true), color: socBands(soc),
        detail: solarSocMinutes === null ? 'BMS 802 closed-loop' : `BMS 802 closed-loop · ${solarSocMinutes} min ago` },
      temperature: { label: fmt(temperature?.fahrenheit, ' °F', 1), color: solarTemperatureColor(temperature?.fahrenheit),
        detail: 'LFP window · alerts ≤36 °F / ≥113 °F' },
      capacity: { label: fmt(capacity?.value, ' Ah'), color: 'blue', detail: 'BMS reported · 400 Ah bank' },
      health: { label: health.state === 'ok' ? 'OK' : health.label === 'Absent' ? 'DATA INVALID' : comms || '—',
        color: healthColor, background: healthColor === 'white' ? '#8B0000' : null, detail: 'LYNK II · comms + presence' },
    },
    solarBatterySources: { soc: receipt, socAge: solarSocClock === null ? null : { item: 'BMS_SOC_LastUpdate', observedAt: solarSocClock },
      temperature, capacity, auxSha256 },
    solarBatteryNextEvaluationAt,
    overviewCapacity: capacity ? { label: fmt(capacity.value, ' Ah'), color: soc === null ? null : socBands(soc) } : null,
    capacitySource: capacity ? { observedAt: capacity.observedAt, recordedAt: capacity.recordedAt, validUntil: capacity.validUntil,
      reportSha256: auxSha256, colorBasisRecordedAt: receipt?.recordedAt ?? null, colorValidUntil: receipt?.validUntil ?? null } : null,
    nextEvaluationAt: Math.min(solarBatteryNextEvaluationAt, runtime.nextEvaluationAt),
    provenance: { runtime: runtime.provenance, soc: receipt, temperature: temperature ? { observedAt: temperature.observedAt, recordedAt: temperature.recordedAt, validUntil: temperature.validUntil, reportSha256: auxSha256 } : null } }
}
