import { readChargerSource } from './overviewBatteryDc.js'
import { createHash } from 'node:crypto'
import { freshCurrentSoc, retainSocReading } from '../../lib/battery/currentSoc.js'
import { atomicSocFreshness } from '../../lib/alerts/atomicSoc.js'
import { freshSocSparkline } from '../../lib/charts/socSparkline.js'
import { prepareHistorySeries, smoothSocDisplay } from '../../lib/charts/historyPipeline.js'
import { batteryDirectionState, batteryIcon } from '../../lib/ui/homeCardState.js'
import { fmt, num, socBands } from '../../lib/openhab/values.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'
import { prepareSparklineExtent } from './liveHistorySparkline.js'
import { prepareBatteryRuntime } from './batteryRuntime.js'
import { readPowerTerminal } from './powerEvidence.js'

export const BATTERY_CARD_ITEMS = ['BMS_Comms_Status', 'BMS_DevicePresent', 'BMS_SOC_Evidence_JSON', 'BatteryIcon', 'Power_Evidence_JSON', 'ChargerStatus', 'BMS_TimeToDischarge_Smoothed', 'BMS_TimeToFull_Smoothed']

export function prepareBatteryCard(items, nowMs, previous = null, rows = [], runtime = prepareBatteryRuntime(items, nowMs)) {
  if (!Array.isArray(rows) || rows.length > 300000) throw Error('Battery history bound exceeded')
  const current = freshCurrentSoc(items, nowMs), retained = retainSocReading(previous, items, nowMs)
  const receipt = current === null ? null : atomicSocFreshness(items.BMS_SOC_Evidence_JSON, nowMs)
  const value = current ?? retained?.soc ?? null, held = current === null && retained !== null
  const color = socBands(value)
  const receiptExpected = Object.hasOwn(items, 'Power_Evidence_JSON')
  const terminal = readPowerTerminal(items.Power_Evidence_JSON, 'battery.dc_power_w', nowMs)
  const currentAmps = num(items.DCData_Current), voltage = num(items.DCData_Voltage)
  const terminalWatts = receiptExpected ? terminal?.watts ?? null :
    num(items.DCData_Native_Power) ?? (currentAmps !== null && voltage > 0 ? currentAmps * voltage : null)
  const direction = batteryDirectionState(receiptExpected ? terminalWatts : terminalWatts ?? currentAmps)
  const charger = readChargerSource(items, nowMs)
  const spark = freshSocSparkline(rows, items.BMS_SOC_Evidence_JSON, nowMs, current)
  let points = []
  try { points = smoothSocDisplay(prepareHistorySeries(spark.data, { widthPx: 320, pointBudget: 640, allowedUnits: ['', '%'] }).displaySegments.flat()) } catch { /* preserve unavailable compact history */ }
  let last = points.at(-1)
  if (spark.sourceEndpoint && spark.sourceEndpoint.time === last?.time && spark.sourceEndpoint.value === last.rawValue) {
    last = { ...last, value: spark.sourceEndpoint.value }; points[points.length - 1] = last
  }
  const tail = last && Number.isFinite(spark.heldUntil) && spark.heldUntil > last.time ? [[last.time, last.value], [spark.heldUntil, last.value]] : []
  const sparkPoints = points.map(point => [point.time, point.value])
  const xAxis = prepareSparklineExtent(sparkPoints, tail)
  const displayId = createHash('sha256').update(JSON.stringify({ points: sparkPoints, tail, xAxis })).digest('hex')
  const title = held ? `Last valid SoC received ${new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE, dateStyle: 'short', timeStyle: 'medium' }).format(retained.recordedAt)}; awaiting a valid update` : null
  return { retained, terminalWatts, nextEvaluationAt: Math.min(receipt?.validUntil ?? Infinity, terminal?.validUntil ?? Infinity, runtime.nextEvaluationAt), data: {
    value, valueLabel: value === null ? '—' : `${Math.round(value)}%`, held, heldLabel: held ? 'Last known · stale' : null, title, color,
    chartLabel: value === null ? 'Open Battery chart; current SoC unavailable' : `Open Battery chart; ${held ? 'last known' : 'current'} SoC ${Math.round(value)}%`,
    currentLabel: fmt(items.DCData_Current, ' A', 1), icon: batteryIcon(items.BatteryIcon), direction, charging: direction.text === 'charging',
    chargerLabel: charger ? items.ChargerStatus : 'unavailable',
    emptyLabel: runtime.emptyLabel, fullLabel: runtime.fullLabel,
    spark: { displayId, points: sparkPoints, tail, xAxis, curve: 0.25, tailType: 'solid', connectNulls: true,
      title: 'Tail is a held historical value, not a fresh sensor reading' },
    provenance: { charger, runtime: runtime.provenance, terminalSource: receiptExpected ? 'Power_Evidence_JSON' : 'legacy_signed_telemetry',
      terminalObservedAt: terminal?.observedAt ?? null, terminalValidUntil: terminal?.validUntil ?? null,
      receiptRecordedAt: receipt?.recordedAt ?? null, receiptValidUntil: receipt?.validUntil ?? null,
      retainedRecordedAt: retained?.recordedAt ?? null, retainedValidUntil: retained?.validUntil ?? null },
  } }
}
