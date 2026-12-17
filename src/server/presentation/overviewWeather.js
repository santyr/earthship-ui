import { compactTemperatureSparkline } from './liveHistorySparkline.js'

export function prepareOverviewWeather(station, extrema, history, nowMs) {
  const source = station?.status === 'available' && Date.parse(station.validUntil) > nowMs ? station : null
  const data = source?.data, conditions = data?.mainUiConditions
  const indoor = conditions?.conditions.find(card => card.title === 'Indoor')
  const outdoor = conditions?.conditions.find(card => card.title === 'Outdoor')
  const sky = conditions?.conditions.find(card => card.title === 'Sky')
  const humidity = title => conditions?.conditions.find(card => card.title === title)?.label ?? '—'
  const wind = conditions?.windRain.find(card => card.title === 'Wind')
  const gust = conditions?.windRain.find(card => card.title === 'Gust')
  const rain = data?.station?.rain
  const rainCard = conditions?.windRain.find(card => card.title === 'Rain Today')
  const pressure = data?.pressure
  const pressureCard = conditions?.conditions.find(card => card.title === pressure?.label)
  const rolling = value => value ? `Past 24 h · ${value}` : null
  return {
    cards: [
      { title: 'Inside', label: indoor?.label ?? '—', icon: indoor?.icon, color: indoor?.color,
        detail: `Humidity ${humidity('Indoor Humidity')}`, extrema: rolling(extrema?.indoor),
        spark: compactTemperatureSparkline(history.indoorSpark) },
      { title: 'Outside', label: outdoor?.label ?? '—', icon: sky?.icon ?? outdoor?.icon, color: outdoor?.color,
        detail: `Humidity ${humidity('Humidity')}`, extrema: rolling(extrema?.outdoor),
        spark: compactTemperatureSparkline(history.outdoorSpark) },
      { title: 'Wind', label: wind?.label ?? '—', icon: wind?.icon, color: wind?.color,
        detail: wind?.subtitle, extrema: gust ? `Gust ${gust.label}` : null },
      { title: pressure?.label ?? 'Station pressure', label: pressure?.value == null ? '—' : `${pressure.valueLabel} inHg`,
        icon: pressure?.status?.icon ?? 'iconify:mdi:gauge', color: pressureCard?.color, detail: pressure?.status?.label },
      { title: 'Rain', label: data?.rainDisplay?.homeValue ?? '—', icon: rainCard?.icon, color: rainCard?.color,
        detail: rain?.day === null && Number.isFinite(rain.recordedDay) ? 'Recorded today' : null,
        extrema: data?.rainDisplay?.homeFooter ? `${data.rainDisplay.homeFooter}${rain?.week === null && Number.isFinite(rain.recordedWeek) ? ' recorded' : ''}` : null },
    ],
    status: data?.feedHealth?.label === 'Fresh' ? null : data?.feedHealth?.label === 'Partial'
      ? 'Some local weather readings unavailable' : 'Local weather station unavailable',
  }
}
