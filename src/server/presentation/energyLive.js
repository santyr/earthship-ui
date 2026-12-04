import { createHash } from 'node:crypto'
import { freshCurrentSoc } from '../../lib/battery/currentSoc.js'
import { atomicSocFreshness } from '../../lib/alerts/atomicSoc.js'
import { freshBmsAuxReadings } from '../../lib/battery/auxTemperature.js'
import { bmsHealthPresentation } from '../../lib/alerts/batteryHealth.js'
import { num, fmt, socBands } from '../../lib/openhab/values.js'
import { prepareBatteryRuntime } from './batteryRuntime.js'
export const ENERGY_LIVE_ADDITIONAL_ITEMS = ['BMS_Runtime_Basis', 'BMS_Aux_Evidence_JSON', 'BMS_Charge_Cycles', 'BMS_Capacity_Remaining_Ah']
export function prepareEnergyLive(items, nowMs, runtime = prepareBatteryRuntime(items, nowMs)) {
  const soc = freshCurrentSoc(items, nowMs), receipt = soc === null ? null : atomicSocFreshness(items.BMS_SOC_Evidence_JSON, nowMs)
  const { temperature, capacity } = freshBmsAuxReadings(items.BMS_Aux_Evidence_JSON, nowMs)
  const auxSha256 = temperature || capacity ? createHash('sha256').update(items.BMS_Aux_Evidence_JSON).digest('hex') : null
  const pv = num(items.MPPT60_EnergyFromPV_Today)
  return { data: { socLabel: soc === null ? '—' : `${Math.round(soc)}%`, socColor: socBands(soc),
    runtimeLabel: runtime.emptyLabel, basisLabel: runtime.basisLabel,
    pvTodayLabel: pv === null ? '—' : pv.toFixed(1), temperatureLabel: fmt(temperature?.fahrenheit ?? null, '°'),
    cyclesLabel: fmt(items.BMS_Charge_Cycles), capacityLabel: fmt(items.BMS_Capacity_Remaining_Ah, ' Ah', 1), health: bmsHealthPresentation(items.BMS_Comms_Status, items.BMS_DevicePresent) },
    overviewCapacity: capacity ? { label: fmt(capacity.value, ' Ah'), color: soc === null ? null : socBands(soc) } : null,
    capacitySource: capacity ? { observedAt: capacity.observedAt, recordedAt: capacity.recordedAt, validUntil: capacity.validUntil,
      reportSha256: auxSha256, colorBasisRecordedAt: receipt?.recordedAt ?? null, colorValidUntil: receipt?.validUntil ?? null } : null,
    nextEvaluationAt: Math.min(receipt?.validUntil ?? Infinity, temperature?.validUntil ?? Infinity, temperature?.publicationDeadline ?? Infinity,
      capacity?.validUntil ?? Infinity, capacity?.publicationDeadline ?? Infinity, runtime.nextEvaluationAt),
    provenance: { runtime: runtime.provenance, soc: receipt, temperature: temperature ? { observedAt: temperature.observedAt, recordedAt: temperature.recordedAt, validUntil: temperature.validUntil, reportSha256: auxSha256 } : null } }
}
