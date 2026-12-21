import { OVERVIEW_DC_RECEIPT, readBatteryDcMeasurements, readChargerSource } from './overviewBatteryDc.js'
import { createHash } from 'node:crypto'
import { freshCurrentSoc, retainSocReading } from '../../lib/battery/currentSoc.js'
import { atomicSocFreshness } from '../../lib/alerts/atomicSoc.js'
import { freshSocSparkline } from '../../lib/charts/socSparkline.js'
import { prepareHistorySeries, smoothSocDisplay } from '../../lib/charts/historyPipeline.js'
import { batteryDirectionState, batteryIcon, HOME_STATE_COLORS } from '../../lib/ui/homeCardState.js'
import { fmt, socBands } from '../../lib/openhab/values.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'
import { prepareSparklineExtent } from './liveHistorySparkline.js'
import { measuredSocLabel, prepareBatteryRuntime } from './batteryRuntime.js'
import { readPowerTerminal } from './powerEvidence.js'

const chargerFaults = new Set(['Charge Fault', 'AC Fault', 'Ground Fault'])

export const BATTERY_CARD_ITEMS = ['BMS_Comms_Status', 'BMS_DevicePresent', 'BMS_SOC_Evidence_JSON', 'BatteryIcon', 'Power_Evidence_JSON', OVERVIEW_DC_RECEIPT, 'ChargerStatus', 'BMS_TimeToDischarge_Smoothed', 'BMS_TimeToFull_Smoothed']

export function prepareBatteryCard(items, nowMs, previous = null, rows = [], runtime = prepareBatteryRuntime(items, nowMs),
  { current: amps } = readBatteryDcMeasurements(items[OVERVIEW_DC_RECEIPT], nowMs)) {
  if (!Array.isArray(rows) || rows.length > 300000) throw Error('Battery history bound exceeded')
  const current = freshCurrentSoc(items, nowMs), retained = retainSocReading(previous, items, nowMs)
  const receipt = current === null ? null : atomicSocFreshness(items.BMS_SOC_Evidence_JSON, nowMs)
  const value = current ?? retained?.soc ?? null, held = current === null && retained !== null
  const color = socBands(value)
  // Current and terminal power have independent native clocks. Neither a
  // scalar Item update nor the other terminal can renew a missing sample.
  const terminal = readPowerTerminal(items.Power_Evidence_JSON, 'battery.dc_power_w', nowMs)
  const terminalWatts = terminal?.watts ?? null
  const direction = batteryDirectionState(terminalWatts)
  const charger = readChargerSource(items, nowMs)
  const chargerLabel = charger ? items.ChargerStatus : 'unavailable'
  const finishing = current === 100 && chargerLabel === 'Absorption' && terminalWatts > 0
  const valueLabel = measuredSocLabel(value)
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
  return { retained, terminalWatts, nextEvaluationAt: Math.min(receipt?.validUntil ?? Infinity, terminal?.validUntil ?? Infinity,
    amps?.source.validUntil ?? Infinity, runtime.nextEvaluationAt), data: {
    value, valueLabel, held, heldLabel: held ? 'Last known · stale' : null, title, color,
    chartLabel: value === null ? 'Open Battery chart; current SoC unavailable' : `Open Battery chart; ${held ? 'last known' : 'current'} SoC ${valueLabel}. Battery flow ${direction.text}. Controller ${chargerLabel}.${finishing ? ' Finishing charge, completion time unknown.' : ''}`,
    currentLabel: fmt(amps?.value, ' A', 1), icon: batteryIcon(items.BatteryIcon), direction, charging: direction.text === 'charging',
    chargerLabel, chargerColor: chargerFaults.has(chargerLabel) ? HOME_STATE_COLORS.negative : '#c7cfd9',
    emptyLabel: runtime.emptyLabel, fullLabel: finishing ? 'Finishing' : runtime.fullLabel,
    spark: { displayId, points: sparkPoints, tail, xAxis, curve: 0.25, tailType: 'solid', connectNulls: true,
      title: 'Tail is a held historical value, not a fresh sensor reading' },
    provenance: { charger, runtime: runtime.provenance, current: amps?.source ?? null, terminalSource: 'Power_Evidence_JSON',
      terminalObservedAt: terminal?.observedAt ?? null, terminalValidUntil: terminal?.validUntil ?? null,
      receiptRecordedAt: receipt?.recordedAt ?? null, receiptValidUntil: receipt?.validUntil ?? null,
      retainedRecordedAt: retained?.recordedAt ?? null, retainedValidUntil: retained?.validUntil ?? null },
  } }
}
