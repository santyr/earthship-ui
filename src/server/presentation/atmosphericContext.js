import { atmosphericCapabilityAt } from '../../lib/weather/atmosphericForecast.js'

const labels = { temperature: 'temperature', dewpoint: 'dew point', pressure: 'sea-level pressure', speed: 'scalar wind', u: 'wind u', v: 'wind v', total: 'total cloud', high: 'high cloud', medium: 'mid cloud', low: 'low cloud' }
const comparisons = { forecast_air_drier: 'Forecast outdoor air is drier than current qualified indoor air.', forecast_air_wetter: 'Forecast outdoor air is wetter than current qualified indoor air.', similar_vapor_pressure: 'Forecast outdoor and current qualified indoor air have similar vapor pressure.' }
const dependencies = {
  qualified_indoor_temperature_and_relative_humidity: 'Qualified indoor temperature and humidity required.',
  compatible_same_zone_indoor_temperature_and_humidity: 'Compatible indoor temperature and humidity from the same zone required.',
  forecast_dewpoint: 'Forecast dew point unavailable.',
  outdoor_target_within_two_hours: 'Indoor comparison requires an outdoor target within two hours.',
  indoor_temperature_outside_diagnostic_domain: 'Indoor temperature is outside the moisture diagnostic domain.',
  indoor_evidence_expired: 'Indoor evidence expired; qualified current temperature and humidity required.',
}
const number = (value, unit = '', digits = 1) => typeof value === 'number' && Number.isFinite(value) ? `${value.toFixed(digits)}${unit}` : 'unavailable'

// product must come from the existing capability validator at nowMs. Its owner
// alone computes moisture diagnostics and independently withdraws expired groups.
export function prepareAtmosphericContext({ product, hours = [], nowMs = Date.now(), timezone = 'America/Denver' }) {
  if (!Array.isArray(hours) || hours.length > 12 || !Number.isFinite(nowMs)) throw Error('Invalid atmospheric window')
  const age = at => { const minutes = Math.max(0, Math.floor((nowMs - Date.parse(at)) / 60000)); return minutes < 60 ? `${minutes}m` : `${Math.floor(minutes / 60)}h` }
  const hourLabel = at => new Date(at).toLocaleTimeString('en-US', { timeZone: timezone, hour: 'numeric', minute: '2-digit' })
  const moisture = product?.atmosphere?.moisture
  const missing = (moisture?.missingDependencies ?? []).map(reason => dependencies[reason]).filter(Boolean).join(' ')
  const available = hours.map(hour => atmosphericCapabilityAt(product, hour.at)).filter(Boolean)
  const rows = available.map(hour => {
    const unique = new Map()
    for (const [name, source] of Object.entries(hour.fieldSources ?? {})) {
      if (!source) continue
      if (!unique.has(source.ref_sha256)) unique.set(source.ref_sha256, { source, labels: [] })
      unique.get(source.ref_sha256).labels.push(labels[name])
    }
    const qualified = moisture?.targetAt === hour.at && moisture.mode === 'qualified_comparison'
    const moistureText = moisture?.targetAt !== hour.at ? 'Indoor moisture comparison unavailable for this forecast hour.'
      : qualified ? `${comparisons[moisture.comparison]} Indoor ${number(moisture.indoorTemperatureF, '°F')} / ${number(moisture.indoorRelativeHumidityPct, '% RH')}; vapor pressure outside ${number(moisture.outdoorVaporPressureHpa, ' hPa', 2)}, inside ${number(moisture.indoorVaporPressureHpa, ' hPa', 2)}.`
        : `${missing} Outdoor vapor pressure: ${number(moisture.outdoorVaporPressureHpa, ' hPa', 2)}.`
    return { at: hour.at, label: hourLabel(hour.at), quantities: [
      `Dew point: ${number(hour.dewpointF, '°F')}`,
      `Diagnostic RH: ${number(hour.relativeHumidityPct, '%')}`,
      `Sea-level pressure: ${number(hour.pressureHpa, ' hPa')}`,
      `Scalar mean wind: ${number(hour.scalarSpeedMph, ' mph')}`,
      `Mean vector: ${number(hour.vectorMagnitudeMph, ' mph')} from ${number(hour.windFromDegrees, '°', 0)}`,
      `Cloud total ${number(hour.clouds.total, '%', 0)} · high ${number(hour.clouds.high, '%', 0)} · mid ${number(hour.clouds.medium, '%', 0)} · low ${number(hour.clouds.low, '%', 0)}`,
    ], moistureText, moistureQualified: qualified,
    sources: [...unique.values()].map(({ source, labels }) => ({ id: source.ref_sha256,
      title: `Run ${source.run_id}; available ${source.available_at}`,
      text: `${labels.join(', ')}: initialized ${age(source.initialized_at)} ago; available ${age(source.available_at)} ago`,
    })) }
  })
  const result = { hours: rows,
    scanNote: product?.atmosphere?.selectionTruncated ? 'Source scan reached its limit; some fields may be unavailable.' : null,
    withheldNote: product?.atmosphere?.withheldSources ? `${product.atmosphere.withheldSources} unavailable original sources withheld.` : null,
  }
  if (Buffer.byteLength(JSON.stringify(result)) > 65536) throw Error('Atmospheric presentation exceeds bound')
  return result
}
