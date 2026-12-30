import { createConnectionProducer } from './connection.js'
import { prepareSharedEmbeddings } from './sharedEmbeddings.js'
import { GOAT_FEEDING_ITEMS, createGoatFeedingsProducer } from './goatFeedings.js'
import { createOpenhabStateEvents } from '../controls/resultEvents.js'
import { createClockProducer } from './clock.js'
import { createControlInteractionRuntime } from '../controls/runtime.js'
import { CONTROL_ITEMS, CONTROL_THINGS, createControlsReader, prepareControls } from './controls.js'
import { TELEMETRY_ALERT_ITEMS, createTelemetryAlertReader, createTelemetryAlertProducer } from './telemetryAlerts.js'
import { prepareEnergyAnalytics } from './energyAnalytics.js'
import { prepareProfiledEnergy, createProfiledEnergyReader, createCalibratedEnergyReader } from './profiledEnergy.js'
import { prepareWeatherSensitivity, createWeatherSensitivityReader } from './weatherSensitivity.js'
import { prepareSolarOutlook } from './solarOutlook.js'
import { prepareSharedForecastPanels, readSharedEnergyPerformance } from './sharedForecastPanels.js'
import { prepareEnergyMonitoring, createEnergyMonitoringReader } from './energyMonitoring.js'
import { prepareHouseholdInspection, createHouseholdInspectionReader } from './householdInspection.js'
import { prepareShadeObservations, createShadeObservationsReader } from './shadeObservations.js'
import { readSharedThermalPerformance } from './sharedThermalPerformance.js'
import { prepareThermalModel } from './thermalModel.js'
import { HOME_HISTORY_ITEMS } from './homeHistory.js'
import { HOME_LIVE_ITEMS, createHomeLiveProducer, createHomeLiveSources } from './homeLive.js'
import { createIndoorOverlay } from './modalTemperature.js'
import { createModalHistoryOwner } from './modalHistoryOwner.js'
import { MODAL_CHART_IDS, MODAL_HISTORY_ITEMS } from './modalHistory.js'
import { BITCOIN_CARD_ITEMS, createBitcoinCardProducer } from './bitcoinCard.js'
import { prepareStorageForecast, createLegacyStorageReader } from './storageForecast.js'
import { createMultidayCutoffReader } from './multidayCutoff.js'
import { createLegacyEnergyReader, createEnergyForecastProducer, prepareEnergyForecast } from './energyForecast.js'
import { createTerrainProducer } from './terrain.js'
import { ASTRONOMY_ITEMS, ASTRONOMY_THINGS, createAstronomyProducer } from './astronomyProducer.js'
import { createHistoryReader } from './historyReader.js'
import { createStationHistoryRecovery } from './stationHistoryRecovery.js'
import { createSolarDiagnosticHistory, SOLAR_DIAGNOSTIC_CHART } from './solarDiagnosticHistory.js'
import { SOLAR_DIAGNOSTIC_TREND_ITEMS } from './solarDiagnosticTrends.js'
import { createSolarNativeTelemetryOwner, solarStationDetail, SOLAR_NATIVE_TELEMETRY_ITEMS } from './solarNativeTelemetry.js'
import { createOutdoorExtremaProducer, OUTDOOR_TEMPERATURE_ITEM } from './outdoorExtrema.js'
import { COMPARISON_ITEMS, createForecastComparisonProducer } from './forecastComparison.js'
import { createSharedStateReader } from './sharedStateReader.js'
import { createLastWeatherForecast } from './lastWeatherForecast.js'
import { createForecastProducer } from './forecastProducer.js'
import { prepareForecastWithDetails, FORECAST_DETAIL_SCOPES } from './forecastDetails.js'
import { createWeatherSupplementReader } from './weatherSupplementReader.js'
import { createForecastInputsReader } from './forecastInputsReader.js'
import { createLegacyForecastReader } from './legacyDailyForecast.js'
import { createOpenhabItemReader } from './itemReader.js'
import { createStationProducer } from './stationProducer.js'
import { FRONT_HOUSE_TEMPERATURE_ITEMS, FRONT_HOUSE_TEMPERATURE_SCOPE } from './frontHouseTemperature.js'
import { SKY_PRESENTATION_ITEMS } from './mainUiStationConditions.js'
import { createPresentationSnapshots } from './snapshots.js'
import { projectedSnapshotSource } from './projectedSnapshotSource.js'
import { createSharedWeatherSources } from './sharedWeatherScopes.js'
import { householdAdviceHeaderSource, householdAdviceSource, prepareHouseholdAdvice } from './householdAdvice.js'
import { createPresentationHttp } from './http.js'
import { createInlineHistoryOwner, INLINE_HISTORY_ITEMS, INLINE_BATTERY_ITEMS } from './inlineHistory.js'
import { createInlineHistoryHttp, createRegisteredChartHttp } from './inlineHistoryHttp.js'

// The same owner is mounted by development, preview and the production HTTP
// host. Construction/build alone never starts acquisition.
export function householdPresentationPlugin({ upstream, authorization, scopes = [], presentationSources = new Map(), fetchImpl, terrainReader, releaseMode = 'maintenance', sharedStateEnabled = process.env.VITE_HOUSEHOLD_SHARED_STATE === 'true', householdStatePath, sharedStateReader, sharedThermalPerformancePath = process.env.EARTHSHIP_SHARED_THERMAL_PERFORMANCE_PATH, lastWeatherPath = null }) {
  const snapshots = createPresentationSnapshots({ maxScopes: 49 })
  presentationSources = new Map(presentationSources)
  const adviceSource = sharedStateEnabled ? 'forecast-advice' : 'thermal-model'
  presentationSources.set('household-advice', householdAdviceSource(snapshots, adviceSource))
  if (sharedStateEnabled) presentationSources.set('solar-summary',
    projectedSnapshotSource(snapshots, 'solar-outlook', 'solar-summary',
      ({ heatLabel, pvLabel, shadeLabel, issue }) => ({ heatLabel, pvLabel, shadeLabel, issue }),
      ['bundleId', 'origin', 'resourceId', 'sourceValidUntil', 'automaticActuation']))
  if (sharedStateEnabled) presentationSources.set('energy-outlook',
    projectedSnapshotSource(snapshots, adviceSource, 'energy-outlook', 'energyOutlook'))
  presentationSources.set('household-advice-header', householdAdviceHeaderSource(snapshots, adviceSource))
  presentationSources.set('shared-summary', projectedSnapshotSource(snapshots, 'shared-embeddings', 'shared-summary', 'summary'))
  presentationSources.set('shared-temperature-difference', projectedSnapshotSource(snapshots, 'telemetry-alerts',
    'shared-temperature-difference', 'temperatureDifference', ['temperatures', 'station', 'automaticActuation']))
  for (const [scope, source] of createHomeLiveSources(snapshots)) presentationSources.set(scope, source)
  presentationSources.set('shared-earthship-observations', projectedSnapshotSource(snapshots, 'home-live',
    'shared-earthship-observations', 'mainUiObservations', ['extrema', 'observationSources']))
  presentationSources.set('shared-weather-extrema', projectedSnapshotSource(snapshots, 'home-live',
    'shared-weather-extrema', 'weatherExtrema', ['extrema']))
  presentationSources.set('shared-solar-runtime', projectedSnapshotSource(snapshots, 'home-live',
    'shared-solar-runtime', 'solarRuntime', ['solarRuntime']))
  presentationSources.set('shared-overview-battery', projectedSnapshotSource(snapshots, 'home-live',
    'shared-overview-battery', 'overviewBattery', ['overviewBattery']))
  presentationSources.set('shared-overview-weather', projectedSnapshotSource(snapshots, 'home-live',
    'shared-overview-weather', 'overviewWeather', ['overviewWeather']))
  presentationSources.set('shared-overview-solar', projectedSnapshotSource(snapshots, 'home-live',
    'shared-overview-solar', 'overviewSolar', ['overviewSolar']))
  presentationSources.set('shared-overview-fountain', projectedSnapshotSource(snapshots, 'home-live',
    'shared-overview-fountain', 'overviewFountain', ['overviewFountain']))
  presentationSources.set('shared-overview-bitcoin', projectedSnapshotSource(snapshots, 'bitcoin-card',
    'shared-overview-bitcoin', 'overviewBitcoin', ['receiptAt', 'receiptSha256', 'clockMeaning', 'acquisition']))
  const weatherScopes = sharedStateEnabled ? ['shared-weather'] : []
  if (sharedStateEnabled) for (const [scope, source] of createSharedWeatherSources(snapshots)) presentationSources.set(scope, source)
  const http = createPresentationHttp({ snapshots, sources: presentationSources, scopes: [...new Set(['connection-status', 'shared-embeddings', 'goat-feedings', 'clock', 'controls', 'telemetry-alerts', 'energy-analytics', 'profiled-energy', 'weather-sensitivity', 'shared-forecast-panels', 'solar-outlook', 'energy-monitoring', 'household-inspection', 'shade-observations', 'thermal-model', 'station-status', FRONT_HOUSE_TEMPERATURE_SCOPE, 'home-live', 'bitcoin-card', 'zones', 'astronomy', 'outdoor-extrema', 'terrain-daylight', 'energy-forecast', 'storage-forecast', 'forecast-daily', 'forecast-hourly', 'forecast-comparison', 'shared-weather', ...FORECAST_DETAIL_SCOPES, ...scopes, ...presentationSources.keys()])] })
  const legacyItems = sharedStateEnabled ? [] : ['Forecast_10Day_JSON', 'Forecast_Daily_JSON', 'Forecast_Hourly_JSON', 'Thermal_Model_JSON', ...COMPARISON_ITEMS]
  const reader = createOpenhabItemReader({ upstream, authorization, maxItems: 99 + legacyItems.length, maxConcurrent: 8, maxBytes: 262144, things: ASTRONOMY_THINGS, items: [...new Set([...TELEMETRY_ALERT_ITEMS, 'Energy_Analytics_JSON', ...HOME_LIVE_ITEMS, ...GOAT_FEEDING_ITEMS, ...ASTRONOMY_ITEMS, ...INLINE_BATTERY_ITEMS, ...BITCOIN_CARD_ITEMS, ...SOLAR_NATIVE_TELEMETRY_ITEMS, 'WeatherStation_Quality_JSON', 'Shelly_HT1_Indoor_Temperature', 'Weather_Temperature_Evidence_JSON', ...FRONT_HOUSE_TEMPERATURE_ITEMS, ...SKY_PRESENTATION_ITEMS, ...legacyItems])], ...(fetchImpl ? { fetchImpl } : {}) })
  const recoveryPath = process.env.EARTHSHIP_STATION_HISTORY_RECOVERY_PATH
  const recoveryDigest = process.env.EARTHSHIP_STATION_HISTORY_RECOVERY_SHA256
  const recovery = recoveryPath && recoveryDigest ? createStationHistoryRecovery({ path: recoveryPath, digest: recoveryDigest }) : null
  const inlineHistoryReader = createHistoryReader({ upstream, authorization, recovery, items: [...new Set([...INLINE_HISTORY_ITEMS, ...MODAL_HISTORY_ITEMS, ...HOME_HISTORY_ITEMS, ...SOLAR_DIAGNOSTIC_TREND_ITEMS])], maxEntries: 8, maxWindowMs: 30 * 86400000, ...(fetchImpl ? { fetchImpl } : {}) })
  const inlineHistory = createInlineHistoryOwner({ historyReader: inlineHistoryReader, itemReader: reader, snapshots })
  const inlineHttp = createInlineHistoryHttp({ owner: inlineHistory })
  let stationWire, solarSky
  const solarTelemetry = createSolarNativeTelemetryOwner({ reader, readStation: () => {
    const wire = snapshots.read('station-status')
    if (wire !== stationWire) { solarSky = solarStationDetail(JSON.parse(wire)); stationWire = wire }
    return solarSky
  } })
  const solarHistory = createSolarDiagnosticHistory({ reader: inlineHistoryReader,
    readBattery: () => homeLive.readSolarBattery(), readTelemetry: solarTelemetry.read })
  const solarHistoryHttp = createRegisteredChartHttp({ owner: solarHistory, path: '/api/charts/v1/solar',
    chartIds: [SOLAR_DIAGNOSTIC_CHART], allowed: (_chart, hours) => hours === 24 })
  const historyReader = createHistoryReader({ upstream, authorization, recovery, items: [OUTDOOR_TEMPERATURE_ITEM], maxEntries: 1, maxConcurrent: 1, maxWindowMs: 26 * 3600000, ...(fetchImpl ? { fetchImpl } : {}) })
  const extrema = createOutdoorExtremaProducer({ reader: historyReader, snapshots })
  const station = createStationProducer({ reader, snapshots })
  const alertReader = createTelemetryAlertReader({ itemReader: reader })
  const telemetryAlerts = createTelemetryAlertProducer({ reader: alertReader, snapshots })
  const homeLive = createHomeLiveProducer({ reader, historyReader: inlineHistoryReader, snapshots, stationOwner: station,
    onBatteryEvidence: telemetryAlerts.acceptBatteryEvidence })
  const bitcoin = createBitcoinCardProducer({ reader, snapshots })
  const astronomy = createAstronomyProducer({ reader, snapshots })
  const clock = createClockProducer({ snapshots })
  const goatEvents = createOpenhabStateEvents({ upstream, authorization, items: GOAT_FEEDING_ITEMS, ...(fetchImpl ? { fetchImpl } : {}) })
  const connection = createConnectionProducer({events:goatEvents,snapshots})
  const goat = createGoatFeedingsProducer({ reader, events: goatEvents, snapshots })
  const coreReader = sharedStateEnabled
    ? sharedStateReader ?? createSharedStateReader({ path: householdStatePath })
    : createLegacyForecastReader({ itemReader: reader })
  const readAnalytics = async () => (await reader.read('Energy_Analytics_JSON', { waitForCapacity: true })).state
  const analytics = sharedStateEnabled ? null : createEnergyForecastProducer({
    snapshots, scope: 'energy-analytics', sharedStateEnabled, projectPresentation: prepareEnergyAnalytics,
    reader: { async read() { return { raw: await readAnalytics().catch(() => null) } } },
  })
  const controlItems = createOpenhabItemReader({ upstream, authorization, items: CONTROL_ITEMS, things: CONTROL_THINGS, maxConcurrent: 2, maxBytes: 16384, timeoutMs: 5000, ...(fetchImpl ? { fetchImpl } : {}) })
  const controlReader = createControlsReader({ reader: controlItems })
  const controlInteractions = createControlInteractionRuntime({ reader: controlReader, resultReader: controlItems, upstream, authorization, releaseMode, fetchImpl, telemetrySnapshot: () => JSON.parse(snapshots.read('telemetry-alerts') || 'null') })
  const controls = createEnergyForecastProducer({ reader: controlReader, snapshots, scope: 'controls', pollMs: 5000, projectPresentation: (input, options) => prepareControls(input, { ...options, releaseMode }) })
  const embeddings = sharedStateEnabled ? createEnergyForecastProducer({ reader: coreReader, snapshots, scope: 'shared-embeddings', projectPresentation: prepareSharedEmbeddings }) : null
  const lastWeather = createLastWeatherForecast({ path: lastWeatherPath })
  const overlay = sharedStateEnabled ? createIndoorOverlay(lastWeather) : null
  const modalHistory = createModalHistoryOwner({ overlay, historyReader: inlineHistoryReader, itemReader: reader, coreReader, snapshots, station, sharedStateEnabled })
  const modalHttp = createRegisteredChartHttp({ owner: modalHistory, path: '/api/charts/v1/modal', chartIds: MODAL_CHART_IDS })
  const inspection = createEnergyForecastProducer({ reader: createHouseholdInspectionReader(), snapshots, scope: 'household-inspection', projectPresentation: prepareHouseholdInspection })
  const shadeObservations = createEnergyForecastProducer({ reader: createShadeObservationsReader(), snapshots, scope: 'shade-observations', projectPresentation: prepareShadeObservations })
  const thermal = sharedStateEnabled ? null : createEnergyForecastProducer({
    reader: { async read() { return (await reader.read('Thermal_Model_JSON')).state } },
    snapshots, scope: 'thermal-model',
    projectPresentation: (state, options) => prepareThermalModel(state, { ...options, dailySnapshot: JSON.parse(snapshots.read('forecast-daily') || 'null') }),
  })
  const legacyEnergyReader = sharedStateEnabled ? null : createLegacyEnergyReader()
  const calibratedReader = sharedStateEnabled ? null : createCalibratedEnergyReader()
  const profiled = sharedStateEnabled ? null : createEnergyForecastProducer({ reader: createProfiledEnergyReader({ calibratedReader }), snapshots, scope: 'profiled-energy', projectPresentation: prepareProfiledEnergy })
  const sensitivity = sharedStateEnabled ? null : createEnergyForecastProducer({ reader: createWeatherSensitivityReader(), snapshots, scope: 'weather-sensitivity', projectPresentation: prepareWeatherSensitivity })
  const monitoring = sharedStateEnabled ? null : createEnergyForecastProducer({ reader: createEnergyMonitoringReader({ energyReader: legacyEnergyReader }), snapshots, scope: 'energy-monitoring', projectPresentation: prepareEnergyMonitoring })
  const energy = sharedStateEnabled ? null : createEnergyForecastProducer({ reader: legacyEnergyReader, snapshots, sharedStateEnabled })
  const storage = sharedStateEnabled ? null : createEnergyForecastProducer({ reader: createLegacyStorageReader({ energyReader: legacyEnergyReader, calibratedReader }), snapshots, sharedStateEnabled, scope: 'storage-forecast', projectPresentation: prepareStorageForecast })
  const forecastReader = createForecastInputsReader({
    coreReader, supplementReader: createWeatherSupplementReader(),
    readDayReview: sharedStateEnabled && coreReader.readDayReview ? () => coreReader.readDayReview() : undefined,
    readThermalPerformance: sharedStateEnabled ? () => readSharedThermalPerformance(sharedThermalPerformancePath) : undefined,
    readEnergyPerformance: sharedStateEnabled ? () => readSharedEnergyPerformance() : undefined,
    readMultidayCutoff: sharedStateEnabled ? createMultidayCutoffReader() : undefined,
  })
  const forecast = createForecastProducer({
    readAnalytics: sharedStateEnabled ? readAnalytics : null,
    reader: forecastReader, snapshots, lastWeather, additionalScopes: [...FORECAST_DETAIL_SCOPES, ...weatherScopes],
    projectPresentation: (input, options) => prepareForecastWithDetails(input, { ...options, sharedStateEnabled }),
    projectAdvice: sharedStateEnabled ? ({ core, comparison }, nowMs) => prepareHouseholdAdvice(core, nowMs, comparison) : null,
    companionViews: sharedStateEnabled ? {
      'solar-outlook': ({ core, yesterday }, options) => prepareSolarOutlook(core, { ...options, yesterday }),
      'shared-forecast-panels': ({ core, energyPerformance }, options) =>
        prepareSharedForecastPanels(core, { ...options, performance: energyPerformance }),
      'energy-forecast': ({ core }, options) => prepareEnergyForecast(core, { ...options, sharedStateEnabled }),
      'storage-forecast': ({ core, cutoff }, options) => prepareStorageForecast(core, { ...options, sharedStateEnabled, cutoff }),
      'thermal-model': ({ core, thermalPerformance }, options) => {
        const model = prepareThermalModel(core, { ...options, sharedStateEnabled, performance: thermalPerformance })
        overlay.remember(core, model, options.nowMs)
        return model
      },
    } : {},
  })
  const comparison = sharedStateEnabled ? null : createForecastComparisonProducer({ reader, snapshots })
  const terrain = terrainReader ? createTerrainProducer({ reader: terrainReader, snapshots }) : null
  let attached = false, closed = false, server = null
  function start() { if (!closed) { void station.start(); void homeLive.start(); void bitcoin.start(); void forecast?.start(); void comparison?.start(); void extrema.start(); connection.start(); void goat.start(); clock.start(); void astronomy.start(); void terrain?.start(); void energy?.start(); void storage?.start(); void thermal?.start(); void shadeObservations.start(); void inspection.start(); void monitoring?.start(); void embeddings?.start(); void sensitivity?.start(); void profiled?.start(); void analytics?.start(); void telemetryAlerts.start(); void controls.start() } }
  function close() {
    if (closed) return
    closed = true
    server?.off('listening', start); server?.off('close', close)
    homeLive.close(); modalHttp.close(); modalHistory.close(); bitcoin.close(); inlineHttp.close(); inlineHistory.close()
    solarHistoryHttp.close(); solarHistory.close(); solarTelemetry.close(); stationWire = solarSky = null; inlineHistoryReader.close()
    recovery?.close()
    controlInteractions.close(); controls.close(); controlReader.close(); controlItems.close(); telemetryAlerts.close(); alertReader.close(); analytics?.close(); profiled?.close(); calibratedReader?.close(); sensitivity?.close(); embeddings?.close(); monitoring?.close(); inspection.close(); shadeObservations.close(); thermal?.close(); storage?.close(); legacyEnergyReader?.close(); energy?.close(); terrain?.close(); connection.close(); goat.close(); goatEvents.close(); clock.close(); astronomy.close(); extrema.close(); historyReader.close(); station.close(); forecast?.close(); comparison?.close(); reader.close(); forecastReader.close(); http.close(); snapshots.close()
  }
  function attach(host) {
    if (closed || attached) throw Error('Presentation owner already attached or closed')
    attached = true; server = host.httpServer
    host.middlewares.use(controlInteractions.middleware)
    host.middlewares.use(modalHttp.middleware)
    host.middlewares.use(inlineHttp.middleware)
    host.middlewares.use(solarHistoryHttp.middleware)
    host.middlewares.use(http.middleware)
    if (server?.listening) start()
    else server?.once('listening', start)
    server?.once('close', close)
  }
  return { name: 'household-server-presentation', snapshots, configureServer: attach, configurePreviewServer: attach, closeBundle: close }
}
