import { randomUUID } from 'node:crypto'
import { mkdir, rename, unlink, writeFile } from 'node:fs/promises'
import { dirname } from 'node:path'
import { readObservation } from '../../lib/household/observationServer.js'
import { maxEmbeddedWeatherBytes } from './sharedEmbeddings.js'

const schema = 'earthship-last-weather/v1'
const maxViewBytes = 130000
const maxEmbeddedEntryBytes = maxEmbeddedWeatherBytes + 4096
const maxArchiveBytes = 12 * maxViewBytes + 1024
const storedScope = scope => scope === 'shared-weather' || /^forecast-(daily|hourly|detail-[0-9])$/.test(scope)
const timeLabel = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/Denver', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
})

export function createLastWeatherForecast({ path = null, now = Date.now } = {}) {
  let views = {}, savedIssue = null, writing = null, queued = null
  function issueOf(value) {
    const { bundleId, weatherId, issuedAt, detailSha256 } = value.provenance
    return JSON.stringify([bundleId ?? null, weatherId ?? null, issuedAt, detailSha256 ?? null])
  }
  function archiveIdentity(daily, embed) {
    return JSON.stringify([issueOf(daily), embed ? issueOf(embed) : null])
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
    async load() {
      if (!path) return
      try {
        const raw = await readObservation(path, now(), () => true, maxArchiveBytes)
        const stored = JSON.parse(raw)
        const entries = Object.entries(stored.views ?? {})
        const daily = stored.views?.['forecast-daily']
        if (stored.schema !== schema || entries.length > 12 || !eligible('forecast-daily', daily)
          || entries.some(([scope, value]) => scope === 'shared-weather' || !eligible(scope, value) || issueOf(value) !== issueOf(daily))) return
        views = stored.views
        const embedded = stored.embeddedWeather
        if (eligible('shared-weather', embedded)) views['shared-weather'] = embedded
        savedIssue = archiveIdentity(daily, views['shared-weather'])
      } catch { /* A missing or invalid archive has no displayable forecast. */ }
    },
    remember(changes) {
      const daily = changes.find(({ name }) => name === 'forecast-daily')?.value
      if (!eligible('forecast-daily', daily)) return
      const issue = issueOf(daily)
      const priorEmbed = views['shared-weather']
      views = Object.fromEntries(changes.filter(({ name, value }) => eligible(name, value) && issueOf(value) === issue)
        .map(({ name, value: { data, provenance } }) => [name, { data, provenance }]))
      if (!views['shared-weather'] && priorEmbed) views['shared-weather'] = priorEmbed
      const signature = archiveIdentity(daily, views['shared-weather'])
      if (!path || savedIssue === signature) return
      // The previous release reads the same ordered archive and ignores the optional embed.
      const { 'shared-weather': embeddedWeather, ...originalViews } = views
      let bytes = JSON.stringify({ schema, views: originalViews, embeddedWeather })
      if (Buffer.byteLength(bytes) > maxArchiveBytes) bytes = JSON.stringify({ schema, views: originalViews })
      if (Buffer.byteLength(bytes) > maxArchiveBytes) return
      savedIssue = signature
      queued = bytes
      flush()
    },
    read(scope) {
      const retained = views[scope]
      if (!retained) return null
      const { data, provenance } = retained
      const issued = timeLabel.format(Date.parse(provenance.issuedAt))
      const sourceExpiry = timeLabel.format(Date.parse(provenance.sourceValidUntil))
      return { data: {
        ...data,
        lastForecastLabel: `Last forecast · issued ${issued}`,
        lastForecastTitle: `Updates unavailable. Original forecast validity ends ${sourceExpiry}.`,
        ...(scope === 'forecast-daily' ? { homeSolarLabel: 'PV forecast unavailable', energyOutlook: [] } : {}),
      }, provenance, historical: true }
    },
    async settled() { while (writing) await writing },
  }
}
