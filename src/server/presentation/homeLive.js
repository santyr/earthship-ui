import { ENERGY_LIVE_ADDITIONAL_ITEMS, prepareEnergyLive } from './energyLive.js'
import { EARTHSHIP_OBSERVATION_ITEMS, THERMAL_EXTREMA_ITEMS, ZONE_OBSERVATION_ITEMS, prepareEarthshipObservations, thermalExtremaEvidence } from './earthshipObservations.js'
import { createHomeHistoryOwner, prepareHomeHistory } from './homeHistory.js'
import { BATTERY_CARD_ITEMS, prepareBatteryCard } from './batteryCard.js'
import { BATTERY_RUNTIME_EVALUATION_ITEM, MAX_RUNTIME_EVALUATION_BYTES, prepareBatteryRuntime } from './batteryRuntime.js'
import { createHash } from 'node:crypto'
import { evaluateGreywaterSchedule } from '../../lib/ui/greywaterSchedule.js'
import { batteryPowerFlowPresentation, greywaterState, netStateColor, relativeAgeText, solarPvColor } from '../../lib/ui/homeCardState.js'
import { num, splitRoundedMinutes } from '../../lib/openhab/values.js'
import { historyRetryDelay } from './historyReader.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { prepareOverviewWeather } from './overviewWeather.js'
import { projectedSnapshotSource } from './projectedSnapshotSource.js'
import { prepareOverviewSolar, PV_INPUT } from './overviewSolar.js'
import { readPowerTerminal } from './powerEvidence.js'
import { OVERVIEW_CHARGER_CLOCK, OVERVIEW_DC_RECEIPT, OVERVIEW_DC_RECEIPT_LIMIT, prepareOverviewBatteryDc, readBatteryDcMeasurements } from './overviewBatteryDc.js'

const southPumpItem = 'SouthOutlet_Outlet2_Switch'
const lastCirculationItem = 'SouthOutlet_LastAutoRun'
const stateLengths = new Map([
  ['Power_Evidence_JSON', 4096], ['Inverter_AC_Evidence_JSON', 4096], ['BMS_Aux_Evidence_JSON', 4096],
  ['SouthOutlet_AutoStatus', 2048], ['BMS_SOC_Evidence_JSON', 2048],
  [BATTERY_RUNTIME_EVALUATION_ITEM, MAX_RUNTIME_EVALUATION_BYTES],
  [OVERVIEW_DC_RECEIPT, OVERVIEW_DC_RECEIPT_LIMIT],
])
export const HOME_LIVE_ITEMS = [southPumpItem, 'East_Bed_Socket_Outlet_2_Power', 'SouthOutlet_AutoStatus', lastCirculationItem,
  'Inverter_AC_Evidence_JSON', 'MPPT60_EnergyFromPV_Today', BATTERY_RUNTIME_EVALUATION_ITEM,
  OVERVIEW_CHARGER_CLOCK, 'BatteryChargingStatus', ...BATTERY_CARD_ITEMS, ...EARTHSHIP_OBSERVATION_ITEMS, ...ENERGY_LIVE_ADDITIONAL_ITEMS]
const format = (value, signed = false) => value === null ? '—' : `${signed ? value >= 0 ? '+' : '−' : ''}${(signed ? Math.abs(value) : value).toFixed(0)} W`
// Moved from Earthship's existing status presentation; no equipment policy.
function greywaterStatusText(raw) {
  const fields = {};
  if (raw && raw !== 'NULL' && raw !== 'UNDEF') for (const part of String(raw).split(',')) {
    const at = part.indexOf('=');
    if (at !== -1) fields[part.slice(0, at).trim()] = part.slice(at + 1).trim();
  }
  if (!fields.reason) return '—';
  let text = fields.reason.replace(/_/g, ' ');
  const fallback = num(fields.fallbackInMin);
  if (fallback !== null && fallback >= 0) {
    const { total, hours, minutes } = splitRoundedMinutes(fallback);
    text += ` · fallback in ${total < 60 ? `${total}m` : `${hours}h ${minutes}m`}`;
  }
  return text;
}
// A successful GET of a change-only number cannot renew a measurement.
// Keep the native receipt identity and deadline separate from transport time.
function terminalSource(states, item, field, point) {
  return point ? { item, field, observedAt: point.observedAt, validUntil: point.validUntil,
    receiptSha256: createHash('sha256').update(states[item]).digest('hex') } : null
}

export function prepareHomeLive(states, nowMs, { previousSoc = null, batteryRows = [], extremaUpdates = {}, mainUiObservationInputs = null, includeSolarBattery = false } = {}) {
  const runtime = prepareBatteryRuntime(states, nowMs)
  const energy = prepareEnergyLive(states, nowMs, runtime)
  const dc = readBatteryDcMeasurements(states[OVERVIEW_DC_RECEIPT], nowMs)
  const batteryCard = prepareBatteryCard(states, nowMs, previousSoc, batteryRows, runtime, dc)
  const overviewDc = prepareOverviewBatteryDc(states, nowMs, dc)
  const evaluated = evaluateGreywaterSchedule({ south: states[southPumpItem], east: states.East_Bed_Socket_Outlet_2_Power, status: states.SouthOutlet_AutoStatus, now: nowMs })
  const schedule = evaluated.schedule
  const pvInput = readPowerTerminal(states.Power_Evidence_JSON, PV_INPUT, nowMs)
  const inverter = readPowerTerminal(states.Inverter_AC_Evidence_JSON, 'inverter.ac_output_w', nowMs)
  const pv = pvInput?.watts ?? null, load = inverter?.watts ?? null
  const power = {
    solar: terminalSource(states, 'Power_Evidence_JSON', PV_INPUT, pvInput),
    load: terminalSource(states, 'Inverter_AC_Evidence_JSON', 'inverter.ac_output_w', inverter),
  }
  const battery = batteryPowerFlowPresentation(batteryCard.terminalWatts)
  const net = pv === null || load === null ? null : pv - load
  const solarLabel = format(pv), loadLabel = format(load), netLabel = format(net, true)
  const south = greywaterState(states[southPumpItem]), east = greywaterState(states.East_Bed_Socket_Outlet_2_Power);
  const statusText = greywaterStatusText(states.SouthOutlet_AutoStatus);
  const last = relativeAgeText(states[lastCirculationItem], nowMs)
  const reasonLabel = schedule.next !== 'Next unavailable' && statusText !== '—' ? statusText : null
  const extrema = thermalExtremaEvidence(extremaUpdates, nowMs)
  const { mainUiBuffer, mainUiReadings, weatherExtrema, ...earthship } = prepareEarthshipObservations(states, { includeMainUiBuffer: extrema.validUntil !== null,
    mainUi: mainUiObservationInputs ? { ...mainUiObservationInputs, nowMs } : null })
  const circulation = mainUiObservationInputs ? {
    pump: south.label,
    pumpDetail: reasonLabel,
    lastRun: relativeAgeText(states[lastCirculationItem], nowMs, { mainUi: true }),
  } : null
  const observationSources = mainUiReadings ? {
    ...mainUiReadings.sources,
    pumpItemUpdateAt: parseSourceTimestamp(mainUiObservationInputs.itemUpdates[southPumpItem], nowMs),
    lastCirculationAt: parseSourceTimestamp(states[lastCirculationItem], nowMs),
  } : null
  return { retainedSoc: batteryCard.retained, pvInput,
    ...(includeSolarBattery ? { solarBattery: { data: energy.solarBattery, provenance: energy.solarBatterySources,
      validUntil: energy.solarBatteryNextEvaluationAt } } : {}),
    data: { earthship, weatherExtrema: weatherExtrema ?? null, mainUiObservations: { thermalBuffer: mainUiBuffer ?? null, ...mainUiReadings?.data, circulation },
    battery: batteryCard.data, energy: energy.data, solarRuntime: runtime.solar ?? null,
    overviewBattery: { runtime: runtime.solar ?? null, capacity: energy.overviewCapacity, dc: overviewDc.data },
    greywater: { schedule, south: { ...south, running: south.label === 'Running' }, east: { ...east, running: east.label === 'Running' },
      lastRunLabel: last, reasonLabel, color: greywaterState(schedule.running ? 'ON' : schedule.known ? 'OFF' : null).color,
      accessibleLabel: `Greywater status ${schedule.label.toLowerCase()}. ${schedule.next}. ${schedule.detail}`,
      title: `${schedule.detail} Last automatic run ${last}` },
    power: { solarLabel, loadLabel, netLabel, battery, netColor: netStateColor(net), solarColor: solarPvColor(pv),
      accessibleLabel: `Solar input ${solarLabel}, battery ${battery.text}, inverter AC output ${loadLabel}, solar minus AC output ${netLabel}.` },
  }, nextEvaluationAt: Math.min(evaluated.nextEvaluationAt, batteryCard.nextEvaluationAt, energy.nextEvaluationAt, overviewDc.nextEvaluationAt,
    pvInput?.validUntil ?? Infinity, inverter?.validUntil ?? Infinity,
    extrema.validUntil ?? Infinity, mainUiReadings?.nextEvaluationAt ?? Infinity, nowMs + 5000),
  provenance: { power, energy: energy.provenance, solarRuntime: runtime.provenance,
    overviewBattery: { runtime: runtime.provenance, capacity: energy.capacitySource, dc: overviewDc.provenance },
    extrema, observationSources, controllerStatusSha256: typeof states.SouthOutlet_AutoStatus === 'string' ? createHash('sha256').update(states.SouthOutlet_AutoStatus).digest('hex') : null,
    clockMeaning: 'acquisition is transport evidence; controller scheduling retains evaluatedAt and eligibility deadlines' } }
}

export function createHomeLiveSources(snapshots) {
  return new Map([
    ['home-metrics', projectedSnapshotSource(snapshots, 'home-live', 'home-metrics', data => {
      const { outdoor, indoor, gustLabel, gustColor, energy } = data.history ?? {}
      return { greywater: data.greywater, power: data.power, battery: data.battery,
        history: { outdoor, indoor, gustLabel, gustColor, energy } }
    }, ['history', 'controllerStatusSha256', 'clockMeaning', 'acquisition', 'power'])],
    ['home-sparklines', projectedSnapshotSource(snapshots, 'home-live', 'home-sparklines', data => {
      const { outdoorSpark, indoorSpark, pressureSpark } = data.history ?? {}
      return { history: { outdoorSpark, indoorSpark, pressureSpark } }
    }, ['history'])],
    ['energy-live', projectedSnapshotSource(snapshots, 'home-live', 'energy-live', 'energy', ['energy'])],
    ['earthship-live', projectedSnapshotSource(snapshots, 'home-live', 'earthship-live',
      data => ({ earthship: data.earthship, greywater: data.greywater }),
      ['observationSources', 'controllerStatusSha256', 'clockMeaning'])],
  ])
}

export function createHomeLiveProducer({ reader, historyReader, snapshots, stationOwner, onBatteryEvidence, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  const scope = 'home-live'
  const historyOwner = historyReader ? createHomeHistoryOwner({ reader: historyReader, now, onChange: () => { if (running) project() } }) : null
  let runtimeReceiptSeen = false
  let station = null, unsubscribeStation = null, stopExpiryRefresh = null
  let retainedSoc = null, batteryHistory = null, historyPending = null, historyRetryAt = -Infinity
  let solarBattery = null
  let running = false, pending = null, poll = null, evaluation = null, latest = null, generation
  const later = (fn, delay) => { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  function withdraw() { latest = solarBattery = null; cancel(evaluation); evaluation = null; snapshots.unavailable(scope, 'source-unavailable', generation) }
  // Only allow a second retry for distinct, closely spaced deadlines.
  // The time bound limits extra work. It never extends a source lease.
  const retryWindowMs = 32
  function project(attempt = 0, startedAt, firstDeadline) {
    cancel(evaluation); evaluation = null
    if (!running || !latest) return
    const at = now(), lease = latest.acquiredAt + 15000
    if (at >= lease) { withdraw(); return }
    try {
      if (batteryHistory && batteryHistory.acquiredAt + 300000 <= at) batteryHistory = null
      const result = prepareHomeLive(latest.states, at, { previousSoc: retainedSoc, batteryRows: batteryHistory?.rows ?? [],
        extremaUpdates: latest.extremaUpdates, mainUiObservationInputs: { itemUpdates: latest.zoneUpdates, station }, includeSolarBattery: true })
      let deadline = Math.min(lease, result.nextEvaluationAt, batteryHistory ? batteryHistory.acquiredAt + 300000 : Infinity)
      const history = historyOwner ? historyOwner.prepare(station, at, latest.states.MPPT60_EnergyFromPV_Today)
        : prepareHomeHistory(null, station, at, latest.states.MPPT60_EnergyFromPV_Today)
      const { pvTrend, ...homeHistory } = history.data
      const { pvTrend: trendSource, ...histories } = history.provenance.histories
      result.data.history = homeHistory
      result.provenance.history = { ...history.provenance, histories }
      result.data.overviewWeather = prepareOverviewWeather(station, result.data.weatherExtrema, history.data, at)
      result.provenance.overviewWeather = { station: station?.provenance ?? null, stationValidUntil: station?.validUntil ?? null,
        stationAvailable: history.provenance.stationAvailable, extrema: result.provenance.extrema,
        indoorHistory: history.provenance.histories.indoor ?? null, outdoorHistory: history.provenance.histories.outdoor ?? null }
      const eligibleTrendSource = trendSource?.acquiredAt + 300000 > at ? trendSource : null
      const overviewSolar = prepareOverviewSolar(result.pvInput, station, { ...homeHistory, pvTrend }, at, latest.pvDayUpdate, eligibleTrendSource)
      result.data.overviewSolar = overviewSolar.data
      result.provenance.overviewSolar = overviewSolar.provenance
      const fountain = latest.states[southPumpItem], automation = latest.states.SouthOutlet_AutoStatus
      result.data.overviewFountain = {
        label: result.data.greywater.south.label,
        color: fountain === 'ON' ? 'blue' : fountain === 'OFF' ? 'gray' : 'amber',
        detail: !automation || automation === 'NULL' || automation === 'UNDEF' ? 'Automation unavailable'
          : automation.split(',', 1)[0].replace('reason=', '').replaceAll('_', ' '),
      }
      result.provenance.overviewFountain = {
        equipment: { item: southPumpItem, acquiredAt: latest.acquisition[southPumpItem],
          observedAt: parseSourceTimestamp(latest.zoneUpdates[southPumpItem], at) },
        automation: { item: 'SouthOutlet_AutoStatus', acquiredAt: latest.acquisition.SouthOutlet_AutoStatus,
          receiptSha256: result.provenance.controllerStatusSha256 },
      }
      deadline = Math.min(deadline, history.nextEvaluationAt, overviewSolar.nextEvaluationAt)
      retainedSoc = result.retainedSoc
      result.data.battery.provenance.history = batteryHistory ? { starttime: batteryHistory.starttime, endtime: batteryHistory.endtime, acquiredAt: batteryHistory.acquiredAt } : null
      const value = { data: result.data, provenance: { ...result.provenance, acquisition: latest.acquisition }, validUntil: new Date(deadline).toISOString() }
      // A boundary can pass while formatting Home or serializing its wire.
      // Re-evaluate from the same acquisition, with all clocks intact.
      if (snapshots.publishBatch([{ name: scope, value, generation }], { retryOnExpiry: true }) === null) {
        if (attempt === 0) return project(1, at, deadline)
        if (attempt === 1 && startedAt < firstDeadline && firstDeadline <= at && at < deadline) {
          const missedAt = now()
          if (deadline <= missedAt && missedAt - startedAt <= retryWindowMs) return project(2)
        }
        solarBattery = null
        snapshots.unavailable(scope, 'source-expired', generation)
        // Withdraw and yield on a stall, a non-advancing clock or a third miss.
        if (running && latest) evaluation = later(project, 250)
        return
      }
      if (!running || !latest) return // A synchronous subscriber can close the producer.
      solarBattery = { ...result.solarBattery, validUntil: Math.min(lease, result.solarBattery.validUntil) }
      evaluation = later(project, Math.max(1, deadline - now()))
      return result.data.battery
    } catch { withdraw() }
  }
  function refreshAdditionalHistory() {
    void historyOwner?.refresh(station)
  }
  function refreshHistory() {
    refreshAdditionalHistory()
    if (!running || !historyReader || historyPending || now() < historyRetryAt) return
    const historyAttemptAt = now()
    historyRetryAt = historyAttemptAt + 300000
    const range = { starttime: new Date(historyAttemptAt - 6 * 3600000).toISOString(), endtime: new Date(historyAttemptAt).toISOString(), includeStartState: true }
    historyPending = Promise.resolve().then(() => { if (!running) throw Error('closed'); return historyReader.read('BMS_SOC', range) }).then(result => {
      if (!running) return
      if (!Array.isArray(result.rows) || result.rows.length > 300000 || !Number.isFinite(result.acquiredAt) || result.acquiredAt > now()) throw Error('Invalid battery history')
      batteryHistory = result
    }).catch(error => { batteryHistory = null; historyRetryAt = Math.min(historyRetryAt, now() + historyRetryDelay(error)) }).finally(() => { historyPending = null; if (running) project() })
  }
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    refreshHistory()
    cancel(poll); poll = null; generation = snapshots.begin(scope)
    pending = Promise.resolve().then(async () => {
      try {
        const states = {}, clocks = [], acquisition = {}, extremaUpdates = {}, zoneUpdates = {}
        let pvDayUpdate = null
        for (const name of HOME_LIVE_ITEMS) {
          if (!running) return
          try {
            const result = await reader.read(name)
            if (name === BATTERY_RUNTIME_EVALUATION_ITEM) runtimeReceiptSeen = true
            if (typeof result.state !== 'string' || result.state.length > (stateLengths.get(name) ?? 128)
                || !Number.isFinite(result.acquiredAt) || result.acquiredAt > now()) throw Error('Invalid Home input')
            states[name] = result.state; clocks.push(result.acquiredAt)
            acquisition[name] = new Date(result.acquiredAt).toISOString()
            if (THERMAL_EXTREMA_ITEMS.includes(name)) extremaUpdates[name] = result.lastStateUpdate
            if (ZONE_OBSERVATION_ITEMS.includes(name) || name === southPumpItem) zoneUpdates[name] = result.lastStateUpdate
            if (name === 'MPPT60_EnergyFromPV_Today') pvDayUpdate = result.lastStateUpdate
          } catch (error) {
            acquisition[name] = null
            if (name === BATTERY_RUNTIME_EVALUATION_ITEM && (runtimeReceiptSeen || error?.code !== 'openhab-item-not-found')) states[name] = null
          }
        }
        if (!running) return
        if (!clocks.length) { withdraw(); return }
        latest = { states, acquiredAt: Math.min(...clocks), acquisition, extremaUpdates, zoneUpdates, pvDayUpdate }
        const battery = project()
        // Offer only the fresh receipt that supplied this card. History, station
        // updates and expiry projections must never replay a held value.
        if (running && onBatteryEvidence && battery?.held === false && Number.isFinite(battery.value)) {
          try {
            onBatteryEvidence({ state: states.BMS_SOC_Evidence_JSON, acquiredAt: Date.parse(acquisition.BMS_SOC_Evidence_JSON) })
          } catch { /* The independent alert reader continues on its own schedule. */ }
        }
      } catch { if (running) withdraw() }
      finally { pending = null; if (running) poll = later(() => { poll = null; void refresh() }, 5000) }
    })
    return pending
  }
  return { start() {
      if (running) return pending ?? Promise.resolve()
      // Re-evaluate held inputs at a display boundary without polling, renewing
      // the transport lease or forwarding another alarm receipt.
      stopExpiryRefresh = snapshots.refreshOnExpiry?.([scope], project)
      running = true
      const changed = value => { station = value; if (running) { refreshAdditionalHistory(); project() } }
      unsubscribeStation = stationOwner ? stationOwner.subscribeModel(changed)
        : snapshots.subscribe?.('station-status', wire => changed(wire ? JSON.parse(wire) : null))
      return refresh() }, refresh,
    readSolarBattery() { return solarBattery?.validUntil > now() ? solarBattery : null },
    close() {
      running = false; stopExpiryRefresh?.(); stopExpiryRefresh = null
      unsubscribeStation?.(); historyOwner?.close(); station = null
      latest = solarBattery = null; retainedSoc = batteryHistory = null
      cancel(poll); cancel(evaluation); poll = evaluation = null
    },
    get statistics() { return { running, pending: Boolean(pending), timers: Number(poll !== null) + Number(evaluation !== null) } } }
}
