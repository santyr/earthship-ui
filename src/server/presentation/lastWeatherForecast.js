import { createHash, randomUUID } from 'node:crypto'
import { mkdir, rename, unlink, writeFile } from 'node:fs/promises'
import { dirname } from 'node:path'
import { readObservation } from '../../lib/household/observationServer.js'
import { maxEmbeddedWeatherBytes } from './sharedEmbeddings.js'

const schema = 'earthship-last-weather/v1'
const maxViewBytes = 130000
const maxEmbeddedEntryBytes = maxEmbeddedWeatherBytes + 4096
const companionLimits = new Map([['energy-forecast', 12288], ['storage-forecast', 20480], ['thermal-model', 65536]])
const maxArchiveBytes = 12 * maxViewBytes + 1024
const storedScope = scope => scope === 'shared-weather' || /^forecast-(daily|hourly|detail-[0-9])$/.test(scope)
const timeLabel = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/Denver', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
})

export function createLastWeatherForecast({ path = null, now = Date.now } = {}) {
  let views = {}, companions = {}, savedIssue = null, writing = null, queued = null
  // Private optional extension. Bind exact chart points to the accepted card,
  // including its source clocks and product IDs. Never spread it into a view.
  let staged = null, indoor = null
  function fingerprint(provenance, values, times, issuedAt) {
    return createHash('sha256').update(JSON.stringify([provenance, values, times, issuedAt])).digest('hex')
  }
  function checkedCurve(record, provenance) {
    if (!record || !provenance || Buffer.byteLength(JSON.stringify(record)) > 4096) return null
    const { values, times, issuedAt, digest } = record
    const start = Date.parse(provenance.issuedAt)
    if (provenance.source !== 'shared_selected_baseline' || provenance.conditional !== true
      || !Array.isArray(provenance.productIds) || provenance.productIds.length !== 2
      || !provenance.productIds.every(id => typeof id === 'string' && id.length > 0)
      || !Array.isArray(values) || values.length !== 24 || !values.every(Number.isFinite)
      || !Array.isArray(times) || times.length !== 24
      || !times.every((time, i) => time === start + (i + 1) * 3600000)
      || !(Date.parse(issuedAt) <= now() && Date.parse(issuedAt) < Date.parse(provenance.sourceValidUntil))
      || digest !== fingerprint(provenance, values, times, issuedAt)) return null
    return { values, times, issuedAt, digest }
  }
  function issueOf(value) {
    const { bundleId, weatherId, issuedAt, detailSha256 } = value.provenance
    return JSON.stringify([bundleId ?? null, weatherId ?? null, issuedAt, detailSha256 ?? null])
  }
  // A scope can become available after the first projection of an issue.
  function archiveIdentity(daily, embed) {
    return JSON.stringify([
      daily ? issueOf(daily) : null,
      embed ? issueOf(embed) : null,
      Object.keys(views).sort(), indoor?.digest ?? null,
      [...companionLimits.keys()].map(scope => companions[scope] ? issueOf(companions[scope]) : null),
    ])
  }
  function eligible(scope, value) {
    if (!storedScope(scope) || value?.data == null || typeof value.data !== 'object') return false
    const issued = Date.parse(value.provenance?.issuedAt), expiry = Date.parse(value.provenance?.sourceValidUntil)
    if (!Number.isFinite(expiry) || !(issued < expiry && issued <= now())
      || Buffer.byteLength(JSON.stringify(value)) > (scope === 'shared-weather' ? maxEmbeddedEntryBytes : maxViewBytes)) return false
    if (scope === 'forecast-daily') return Array.isArray(value.data.days) && value.data.days.length > 0
    if (scope === 'forecast-hourly') return Array.isArray(value.data.icons) && value.data.icons.length > 0
    if (scope === 'shared-weather') {
      const weather = value.data.weather
      return Array.isArray(weather?.days) && weather.days.length > 0 && weather.days.length <= 10
        && typeof weather.stateId === 'string' && typeof weather.bundleId === 'string' && typeof weather.weatherId === 'string'
        && typeof weather.issueLabel === 'string'
        && weather.days.every(day => typeof day?.date === 'string' && Array.isArray(day.hours))
        && weather.days.reduce((total, day) => total + day.hours.length, 0) <= 240
        && weather.stateId === value.provenance.stateId && weather.bundleId === value.provenance.bundleId
        && weather.weatherId === value.provenance.weatherId
    }
    return typeof value.data.date === 'string'
  }
  function eligibleCompanion(scope, value) {
    const limit = companionLimits.get(scope)
    const data = value?.data
    const provenance = value?.provenance
    if (!limit || !data || !provenance || typeof provenance.bundleId !== 'string' || !provenance.bundleId
      || typeof provenance.stateId !== 'string' || !provenance.stateId) return false
    const issued = Date.parse(provenance.issuedAt), expiry = Date.parse(provenance.sourceValidUntil)
    if (!(issued < expiry && issued <= now()) || !Number.isFinite(expiry)
      || Buffer.byteLength(JSON.stringify(value)) > limit) return false
    if (scope === 'energy-forecast') {
      return Array.isArray(data.periods) && data.periods.length <= 24
        && typeof data.predictionLabel === 'string' && typeof data.outlookNote === 'string'
    }
    if (scope === 'thermal-model') {
      return data.card?.state === 'ready' && data.card.bundleId === provenance.bundleId
        && data.card.actionWithheld === true && data.card.plot != null
    }
    return Array.isArray(data.forecast?.points) && data.forecast.points.length > 0
      && data.forecast.points.length <= 73 && typeof data.lowLabel === 'string'
  }
  async function save(bytes) {
    const temporary = path + '.' + randomUUID() + '.tmp'
    try {
      await mkdir(dirname(path), { recursive: true, mode: 0o700 })
      await writeFile(temporary, bytes, { flag: 'wx', mode: 0o600 })
      await rename(temporary, path)
    } catch {
      savedIssue = null
    } finally { await unlink(temporary).catch(() => {}) }
  }
  function flush() {
    if (writing || !queued) return
    const bytes = queued
    queued = null
    writing = save(bytes).finally(() => { writing = null; flush() })
  }
  return {
    stageIndoor(provenance, curve) {
      const values = curve.points.map(point => point.state)
      const times = curve.points.map(point => point.time)
      const { issuedAt } = curve.provenance
      const digest = fingerprint(provenance, values, times, issuedAt)
      staged = { provenance, curve: checkedCurve({ values, times, issuedAt, digest }, provenance) }
    },
    readIndoor() {
      if (!indoor) return null
      return { issuedAt: indoor.issuedAt,
        points: indoor.values.map((state, i) => ({ time: indoor.times[i], state })) }
    },
    async load() {
      if (!path) return
      try {
        const raw = await readObservation(path, now(), () => true, maxArchiveBytes)
        const stored = JSON.parse(raw)
        const entries = Object.entries(stored.views ?? {})
        const daily = stored.views?.['forecast-daily']
        if (stored.schema !== schema) return
        if (entries.length <= 12 && eligible('forecast-daily', daily)
          && entries.every(([scope, value]) => scope !== 'shared-weather' && eligible(scope, value) && issueOf(value) === issueOf(daily))) {
          views = stored.views
          if (eligible('shared-weather', stored.embeddedWeather)) views['shared-weather'] = stored.embeddedWeather
        }
        for (const scope of companionLimits.keys()) {
          const value = stored.companions?.[scope]
          if (eligibleCompanion(scope, value)) companions[scope] = value
        }
        indoor = checkedCurve(stored.indoor, companions['thermal-model']?.provenance)
        savedIssue = archiveIdentity(views['forecast-daily'], views['shared-weather'])
      } catch { /* A missing or invalid archive has no displayable forecast. */ }
    },
    remember(changes) {
      const daily = changes.find(({ name }) => name === 'forecast-daily')?.value
      if (eligible('forecast-daily', daily)) {
        const issue = issueOf(daily)
        const priorEmbed = views['shared-weather']
        views = Object.fromEntries(changes.filter(({ name, value }) => eligible(name, value) && issueOf(value) === issue)
          .map(({ name, value: { data, provenance } }) => [name, { data, provenance }]))
        if (!views['shared-weather'] && priorEmbed) views['shared-weather'] = priorEmbed
      }
      for (const { name, value } of changes) {
        if (!eligibleCompanion(name, value)) continue
        const prior = companions[name]
        if (prior && (issueOf(prior) === issueOf(value)
          || Date.parse(prior.provenance.issuedAt) > Date.parse(value.provenance.issuedAt))) continue
        const { data, provenance } = value
        if (name === 'thermal-model') indoor = staged?.provenance === provenance ? staged.curve : null
        companions[name] = { data: name === 'thermal-model' ? { card: {
          ...data.card, modelAgeLabel: null, trainingAgeLabel: null, performance: null, ventWindow: null, peakDeltaLabel: null, massDeltaLabel: null,
        } } : data, provenance }
      }
      staged = null
      const signature = archiveIdentity(views['forecast-daily'], views['shared-weather'])
      if (!path || savedIssue === signature || (!views['forecast-daily'] && !Object.keys(companions).length)) return
      // Older readers still accept the original weather entries and file bound.
      const { 'shared-weather': embeddedWeather, ...originalViews } = views
      const archive = { schema, views: originalViews, embeddedWeather, companions }
      let bytes = JSON.stringify(indoor ? { ...archive, indoor } : archive)
      if (indoor && Buffer.byteLength(bytes) > maxArchiveBytes) bytes = JSON.stringify(archive)
      if (Buffer.byteLength(bytes) > maxArchiveBytes) bytes = JSON.stringify({ schema, views: originalViews, embeddedWeather })
      if (Buffer.byteLength(bytes) > maxArchiveBytes) bytes = JSON.stringify({ schema, views: originalViews })
      if (Buffer.byteLength(bytes) > maxArchiveBytes) return
      savedIssue = signature
      queued = bytes
      flush()
    },
    read(scope) {
      const retained = views[scope] ?? (companionLimits.has(scope) ? companions[scope] : null)
      if (!retained) return null
      const { data, provenance } = retained
      const issued = timeLabel.format(Date.parse(provenance.issuedAt))
      const sourceExpiry = timeLabel.format(Date.parse(provenance.sourceValidUntil))
      const lastForecastLabel = `Last forecast · issued ${issued}`
      const lastForecastTitle = `Updates unavailable. Original forecast validity ends ${sourceExpiry}.`
      if (scope === 'energy-forecast') return {
        data: {
          ...data, lastForecastLabel, lastForecastTitle,
          remainingLabel: data.remainingLabel ? `Last forecast · ${data.remainingLabel.replace('potential left', 'potential at issue')}` : lastForecastLabel,
          predictionLabel: data.predictionLabel.replace('remaining today', 'remaining at issue'),
          accuracyBadge: lastForecastLabel,
          outlookTitle: 'PV Potential · Last Forecast',
          curtailmentTitle: 'Predicted Curtailment · Last Forecast',
          curtailmentActive: false,
          curtailmentLabel: '—',
          curtailmentColor: '#8b93a1',
        }, provenance, historical: true,
      }
      if (scope === 'storage-forecast') return {
        data: {
          ...data, cutoffEstimate: null, lastForecastLabel, lastForecastTitle,
          lowLabel: data.lowLabel.replace('Predicted low SoC', 'Last forecast low SoC').replace(' · dashed', ''),
          lowTitle: lastForecastTitle,
        }, provenance, historical: true,
      }
      if (scope === 'thermal-model') {
        const { modelTiming, ...original } = provenance
        return {
          data: {
            card: { ...data.card, state: 'stale', freshnessLabel: lastForecastLabel,
              modelAgeLabel: null, trainingAgeLabel: null, performance: null },
            advisoryActive: false, advisoryLabel: 'Thermal forecast stale', tomorrowLabel: 'Outdoor forecast unavailable',
            lastForecastLabel, lastForecastTitle,
          }, provenance: original, historical: true,
        }
      }
      return { data: {
        ...data,
        lastForecastLabel, lastForecastTitle,
        ...(scope === 'forecast-daily' ? { homeSolarLabel: 'PV forecast unavailable', energyOutlook: [] } : {}),
      }, provenance, historical: true }
    },
    async settled() { while (writing) await writing },
  }
}
