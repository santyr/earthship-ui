import { fmt } from '../../lib/openhab/values.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { rainPeriodText } from './stationModel.js'

const prefix = 'AmbientWeatherWS2902A_'
export const SKY_PRESENTATION_ITEMS = ['SkyCondition', 'SkyCondition_LastEval']
const skyVariants = {
  CLEAR: ['Clear','iconify:mdi:white-balance-sunny','yellow'],
  PARTLY_CLOUDY: ['Partly cloudy','iconify:bi:cloud-sun-fill','lightblue'],
  OVERCAST: ['Overcast','iconify:bi:clouds-fill','gray'],
  NIGHT: ['Night','iconify:mdi:weather-night','purple'],
  TWILIGHT: ['Twilight','iconify:mdi:weather-sunset','purple'],
}
const temperatureColor = value => value === null ? 'gray' : value < 32 ? 'lightblue' : value < 60 ? 'blue' : value > 85 ? 'red' : 'green'
const humidityColor = (value, low, high) => value === null ? 'gray' : value < low ? 'orange' : value > high ? 'blue' : 'green'
const windColor = (value, middle, high) => value === null || value <= 0 ? 'gray' : value >= high ? 'red' : value >= middle ? 'orange' : 'green'
const detail = (label, value, unit, digits) => value == null ? null : label + fmt(value,unit,digits)
const card = (title, label, icon, color, subtitle = null) => ({title, label, icon, color, subtitle})
function rainLabel(rain, period) {
  const text = rainPeriodText(rain,period)
  const recordedKey = 'recorded' + period[0].toUpperCase() + period.slice(1)
  return rain[period] === null && Number.isFinite(rain[recordedKey]) ? text + ' recorded' : text
}

export function mainUiStationConditions(station, { auxiliary, nowMs, pressure, pressureStatus, compass }) {
  const reading = name => station.current[prefix + name] ?? null
  const skyAt = parseSourceTimestamp(auxiliary.SkyCondition_LastEval, nowMs)
  // The installed sky rule has a two-minute scheduled cadence. The display
  // stops using a held classification after three minutes.
  const skyUntil = skyAt !== null && skyAt + 180000 > nowMs ? skyAt + 180000 : null
  const selectedSky = skyUntil !== null && (station.outdoor.status === 'fresh' || auxiliary.SkyCondition === 'NIGHT')
    && Object.hasOwn(skyVariants,auxiliary.SkyCondition) ? skyVariants[auxiliary.SkyCondition] : null
  const [skyLabel,skyIcon,skyColor] = selectedSky ?? ['Unavailable','iconify:mdi:cloud-alert','gray']
  const outdoor = reading('WeatherDataWs2902a_Temperature'), apparent = reading('ApparentTemperature'), indoor = reading('IndoorSensor_Temperature')
  const outdoorHumidity = reading('WeatherDataWs2902a_RelativeHumidity'), indoorHumidity = reading('IndoorSensor_RelativeHumidity')
  const uv = reading('UVIndex'), uvColor = uv === null ? 'gray' : uv >= 8 ? 'red' : uv >= 6 ? 'orange' : uv >= 3 ? 'yellow' : 'green'
  const speed = reading('WindSpeed'), gust = reading('WindGust'), direction = compass.hasHeading ? 'From ' + compass.headingText : compass.calm ? 'Calm' : null
  const rate = station.rain.rate, rainfall = station.rain.day ?? station.rain.recordedDay ?? station.rain.partialDay
  return {
    data: {
      conditions: [
        card('Outdoor',fmt(outdoor,' °F',1),'iconify:mdi:home-thermometer',temperatureColor(outdoor)),
        card('Sky',skyLabel,skyIcon,skyColor,detail('Solar proxy ',reading('SolarRadiation'),' W/m²',0)),
        card('Humidity',fmt(outdoorHumidity,' %',0),null,humidityColor(outdoorHumidity,25,70),
          detail('Dew point ',reading('DewPointTemperature'),' °F',1)),
        card(pressure.label,fmt(pressure.value,' inHg',2),'iconify:mdi:gauge',
          pressureStatus.direction === 'falling' ? 'orange' : pressureStatus.direction === 'rising' ? 'green' : 'gray',pressureStatus.label),
        card('Feels Like',fmt(apparent,' °F',1),'iconify:mdi:home-thermometer',temperatureColor(apparent)),
        card('Indoor',fmt(indoor,' °F',1),'iconify:mdi:home-thermometer',indoor === null ? 'gray' : indoor < 65 ? 'blue' : indoor > 80 ? 'orange' : 'green'),
        card('Indoor Humidity',fmt(indoorHumidity,' %',0),null,humidityColor(indoorHumidity,30,60)),
        card('UV Index',fmt(uv,'',1),'iconify:mdi:white-balance-sunny',uvColor,reading('UVDanger')),
      ],
      windRain: [
        card('Wind',fmt(speed,' mph',1),'iconify:mdi:weather-windy',windColor(speed,12,25),direction),
        card('Gust',fmt(gust,' mph',1),'iconify:mdi:weather-windy',windColor(gust,15,30),detail('Max today ',reading('MaxDailyWindGust'),' mph',1)),
        card('Rain Rate',fmt(rate,' in/h',2),'iconify:mdi:weather-pouring',rate > 0 ? 'blue' : 'gray',
          `Event ${rainLabel(station.rain,'event')}`),
        card('Rain Today',rainLabel(station.rain,'day'),'iconify:mdi:weather-pouring',rainfall > 0 ? 'blue' : 'gray',
          `Week ${rainLabel(station.rain,'week')} · Month ${rainLabel(station.rain,'month')}`),
      ],
    },
    skyAt,
    skyUntil,
  }
}
