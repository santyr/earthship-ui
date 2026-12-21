import { atomicSocFreshness } from '../../lib/alerts/atomicSoc.js'
import { freshCurrentSoc } from '../../lib/battery/currentSoc.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { batteryIcon } from '../../lib/ui/homeCardState.js'

export const OVERVIEW_DC_RECEIPT = 'BMS_Runtime_Input_Evidence_JSON'
export const OVERVIEW_DC_RECEIPT_LIMIT = 8192
export const OVERVIEW_CHARGER_CLOCK = 'Schneider_ChargerStatus_LastUpdate'
// Live mppt60_native_status_mapper labels 768–788 plus legacy discharge.
// Additional states are display-only. The versioned forecast mapping is independent.
const allowedStages = new Set(['Not Charging', 'Bulk', 'Absorption', 'Overcharge', 'Equalize', 'Float',
  'No Float', 'Constant VI', 'Charger Disabled', 'Qualifying AC', 'Qualifying APS', 'Engaging Charger',
  'Charge Fault', 'Charger Suspend', 'AC Good', 'APS Good', 'AC Fault', 'Charge', 'Absorption Exit Pending',
  'Ground Fault', 'AC Good Pending', 'Discharging'])
const sourceEpoch = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/

function readReceipt(raw, nowMs) {
  if (!Number.isSafeInteger(nowMs) || typeof raw !== 'string' || Buffer.byteLength(raw) > OVERVIEW_DC_RECEIPT_LIMIT) return null
  try {
    const row = JSON.parse(raw)
    return row?.version === 1 && JSON.stringify(row) === raw && row.basis === 'native_runtime_inputs_v1' &&
      sourceEpoch.test(row.streamEpoch) && Number.isSafeInteger(row.sequence) && row.sequence > 0 &&
      Number.isSafeInteger(row.recordedAt) && row.recordedAt > 0 && row.recordedAt <= nowMs ? row : null
  } catch { return null }
}

function readField(receipt, key, min, max, nowMs) {
  const field = receipt?.fields?.[key]
  if (field?.status !== 'valid' || field.reason !== 'ok' ||
    !Number.isSafeInteger(field.observedAt) || field.observedAt <= 0 || field.observedAt > receipt.recordedAt ||
    field.validUntil !== field.observedAt + 90000 || nowMs >= field.validUntil ||
    !Number.isSafeInteger(field.value) || field.value < min || field.value > max) return null
  return {
    value: field.value / 100,
    source: { item: OVERVIEW_DC_RECEIPT, field: key, streamEpoch: receipt.streamEpoch, sequence: receipt.sequence,
      recordedAt: receipt.recordedAt, observedAt: field.observedAt, validUntil: field.validUntil },
  }
}

export function readBatteryDcMeasurements(raw, nowMs) {
  const receipt = readReceipt(raw, nowMs)
  return {
    current: readField(receipt, 'battery.dc_current_ca', -32767, 32767, nowMs),
    voltage: readField(receipt, 'battery.dc_voltage_cv', 4000, 6500, nowMs),
  }
}

export function readChargerSource(items, nowMs) {
  const chargerAt = parseSourceTimestamp(items[OVERVIEW_CHARGER_CLOCK], nowMs)
  return chargerAt !== null && nowMs < chargerAt + 120000 &&
    allowedStages.has(items.ChargerStatus) ? { item: 'ChargerStatus', clockItem: OVERVIEW_CHARGER_CLOCK,
      observedAt: chargerAt, validUntil: chargerAt + 120000 } : null
}

export function prepareOverviewBatteryDc(items, nowMs,
  { current, voltage } = readBatteryDcMeasurements(items[OVERVIEW_DC_RECEIPT], nowMs)) {
  const soc = freshCurrentSoc(items, nowMs)
  const socSource = soc === null ? null : atomicSocFreshness(items.BMS_SOC_Evidence_JSON, nowMs)
  const chargerSource = current && voltage ? readChargerSource(items, nowMs) : null
  const currentLabel = current ? `${current.value.toFixed(2)} A` : '—'
  const voltageLabel = voltage ? `${voltage.value.toFixed(2)} V` : '—'
  const stage = chargerSource ? ` (${items.ChargerStatus})` : ''
  const background = soc === null || !voltage ? null
    : soc <= 12 ? '#800000' : soc <= 30 ? '#CC6600' : soc <= 50 ? '#CCCC00' : '#006600'

  return {
    data: {
      title: current || voltage ? `${currentLabel} | ${voltageLabel}${stage}` : 'Battery voltage and current unavailable',
      socLabel: soc === null ? 'Unavailable' : `${soc}%`,
      icon: soc === null ? 'iconify:mdi:battery-unknown' : batteryIcon(items.BatteryIcon),
      charging: Boolean(current?.value > 0 && soc !== null && items.BatteryChargingStatus === 'ON'),
      background,
      color: background === null ? null : background === '#CCCC00' ? '#000000' : '#FFFFFF',
    },
    provenance: { current: current?.source ?? null, voltage: voltage?.source ?? null, charger: chargerSource,
      soc: socSource ? { item: 'BMS_SOC_Evidence_JSON', recordedAt: socSource.recordedAt, validUntil: socSource.validUntil } : null },
    nextEvaluationAt: Math.min(current?.source.validUntil ?? Infinity, voltage?.source.validUntil ?? Infinity,
      socSource?.validUntil ?? Infinity, chargerSource?.validUntil ?? Infinity),
  }
}
