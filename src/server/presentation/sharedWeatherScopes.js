import { projectedSnapshotSource } from './projectedSnapshotSource.js'

const hourlyScopes = Array.from({ length: 10 }, (_, index) => `shared-weather-hour-${index}`)

export function createSharedWeatherSources(snapshots) {
  const summary = projectedSnapshotSource(snapshots, 'shared-weather', 'shared-weather-summary', data => {
    const { weather, ...presentation } = data
    if (!weather) return data
    return { ...presentation, weather: {
      ...weather,
      days: weather.days.map(({ hours, ...day }, index) => ({ ...day, hourlyScope: hourlyScopes[index] })),
    } }
  })
  const hourly = hourlyScopes.map((scope, index) => [
    scope,
    projectedSnapshotSource(snapshots, 'shared-weather', scope, data => {
      const weather = data.weather
      const day = weather?.days?.[index]
      return day ? { date: day.date, bundleId: weather.bundleId, hours: day.hours } : null
    }),
  ])
  return new Map([['shared-weather-summary', summary], ...hourly])
}
