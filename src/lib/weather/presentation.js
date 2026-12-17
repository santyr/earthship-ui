export { forecastDisplayDay } from './forecastRange.js';
import { CONDITION_COLORS, wmoIcon, wmoLabel, wmoColor } from '../ui/wmo.js';
import { rainAmountText } from '../openhab/values.js';
const finite = value => typeof value === 'number' && Number.isFinite(value);

const minimumDisplayedDepthIn = 0.01;

export const forecastAmountText = value => finite(value) && value >= minimumDisplayedDepthIn ? rainAmountText(value) : null;

// Display bands informed by NWS forecast terminology; these point/hour-mean
// forecasts do not establish sustained-wind duration or an official warning.
export function forecastWindIndicator(row = {}) {
  const wind = forecastWind(Array.isArray(row.hours) ? row.hours : [row]);
  if (!wind || wind.maximum < 15) return null;
  const level = wind.maximum >= 20 ? 'windy' : 'breezy';
  const label = `${level === 'windy' ? 'Windy' : 'Breezy'}${Array.isArray(row.hours) ? ' forecast periods' : ' forecast'}`;
  return {level, label, icon: 'mdi:weather-windy', color: level === 'windy' ? '#f59e0b' : '#94a3b8',
    title: `${label} · ${wind.text}. ${wind.title}`};
}

/** Range of available forecast speeds, retaining the source's wind statistic. */
export function forecastWind(hours = []) {
  const rows = hours.filter(h => !h.missing && finite(h.windMph) && h.windMph >= 0);
  if (!rows.length) return null;
  const speeds = rows.map(h => h.windMph), minimum = Math.min(...speeds), maximum = Math.max(...speeds);
  const low = Math.round(minimum), high = Math.round(maximum);
  const statistics = new Set(rows.map(h => h.windStatistic ?? 'hourly_forecast'));
  const scope = statistics.size > 1 ? 'mixed local hourly mean and native forecast points'
    : statistics.has('local_hour_mean') ? 'local hourly mean forecasts'
      : statistics.has('native_instantaneous') ? 'native instantaneous forecast points' : 'hourly forecasts';
  return {minimum, maximum, count: rows.length, text: `Wind ${low === high ? low : `${low}–${high}`} mph`,
    title: `Range across ${rows.length} available ${scope}.`};
}

/** Zero is known dry, while absent depth and probability remain unavailable. */
export function forecastPrecipitation(row = {}, {hourly = false} = {}) {
  const depth = hourly ? row.precipIn : row.precipSumIn;
  const probability = finite(row.precipPct) && row.precipPct > 0
    ? row.precipPct < 0.5 ? '<1%' : `${Math.round(row.precipPct)}%` : null;
  const amount = forecastAmountText(depth);
  const unavailable = !finite(row.precipPct) && !finite(depth);
  const text = unavailable ? 'Precipitation unavailable' : [probability, amount].filter(Boolean).join(' · ');
  return {probability, amount, unavailable, text, visible: Boolean(text)};
}

/** Presentation derived from forecast quantities, never a synthetic source WMO code. */
export function forecastCondition(row = {}) {
  const condition = skyCondition(row), wind = forecastWindIndicator(row);
  return {...condition, wind, label: wind ? `${condition.label} · ${wind.label}` : condition.label};
}

function skyCondition(row = {}) {
  const code = row.weatherCode;
  if (finite(code) && code >= 0 && wmoLabel(code, row) !== '—') {
    return { icon: wmoIcon(code, row), label: wmoLabel(code, row), color: wmoColor(code, row), basis: 'weather-code' };
  }
  if (Array.isArray(row.hours)) return dailyCondition(row);
  const amount = row.precipIn ?? row.precipSumIn;
  // An hourly depth must be displayable before it supplies a rain glyph.
  // The daily summary without hourly evidence retains its 1 mm glyph threshold.
  const materialDepth = finite(row.precipIn) ? minimumDisplayedDepthIn : 1 / 25.4;
  if (finite(amount) && amount >= materialDepth) {
    return { icon: 'mdi:weather-rainy', label: 'Precipitation forecast · type unspecified', color: CONDITION_COLORS.rain, basis: 'precipitation-amount' };
  }
  if (finite(row.cloudPct) && row.cloudPct >= 0 && row.cloudPct <= 100) {
    const cloud = row.cloudPct;
    const icon = cloud >= 75 ? 'mdi:weather-cloudy'
      : cloud >= 25 ? (row.isDay === false ? 'mdi:weather-night-partly-cloudy' : row.isDay === true ? 'mdi:weather-partly-cloudy' : 'mdi:weather-cloudy')
        : row.isDay === false ? 'mdi:weather-night' : row.isDay === true ? 'mdi:weather-sunny' : 'mdi:cloud-outline';
    const label = cloud >= 75 ? 'Cloudy' : cloud >= 25 ? 'Partly cloudy' : 'Mostly clear';
    return { icon, label: `${label} · ${Math.round(cloud)}% cloud cover`, color: cloud >= 75 ? CONDITION_COLORS.cloudy : cloud < 25 && row.isDay === true ? CONDITION_COLORS.sunny : CONDITION_COLORS.partly, basis: 'cloud-cover' };
  }
  return { icon: 'mdi:help-circle-outline', label: 'Conditions unavailable', color: null, basis: 'unavailable' };
}

// A daily glyph summarizes the majority of qualified daylight periods, not
// the largest daily hazard or the 24-hour mean. These are display thresholds,
// not precipitation probabilities, source condition codes or skill claims.
function dailyCondition(row) {
  let hours = row.hours;
  let skyPoints = row.hours;
  let remainingWindow = false;
  if (row.precipitationScope === 'remaining') {
    const from = Date.parse(row.precipitationFromAt), through = Date.parse(row.precipitationThroughAt);
    remainingWindow = Number.isFinite(from) && Number.isFinite(through) && through > from;
    // Sky values are instantaneous points; rain depths cover completed intervals.
    // A sky point at the rain window start remains valid positive night evidence.
    skyPoints = remainingWindow
      ? hours.filter(h => Date.parse(h.at) >= from && Date.parse(h.at) <= through) : [];
    hours = remainingWindow
      ? hours.filter(h => Date.parse(h.at) > from && Date.parse(h.at) <= through) : [];
  }
  const daylight = hours.filter(h => h.isDay === true);
  const cloudValid = h => finite(h.cloudPct) && h.cloudPct >= 0 && h.cloudPct <= 100;
  const bucket = cloud => cloud < 25 ? 'sunny' : cloud >= 75 ? 'cloudy' : 'partly';
  const cloudsKnown = daylight.length > 0 && daylight.every(cloudValid);
  const clouds = cloudsKnown ? daylight.map(h => h.cloudPct) : [];
  const majority = values => ['sunny', 'cloudy', 'partly', 'wet'].find(value => values.filter(v => v === value).length > values.length / 2);
  const cloudWinner = cloudsKnown ? majority(clouds.map(bucket)) ?? 'partly' : null;
  const cloudPct = cloudWinner ? {sunny: 0, cloudy: 100, partly: 50}[cloudWinner] : row.cloudPct;
  // This module is server-only in the presentation build. A qualified remaining
  // window containing only night periods must not inherit the daily sun glyph.
  // Missing daylight evidence is not proof of night; keep its existing fallback.
  const remainingNight = remainingWindow && skyPoints.length > 0 && skyPoints.every(h => h.isDay === false);
  const sky = forecastCondition({cloudPct, isDay: !remainingNight});
  if (cloudsKnown) sky.label = `${cloudWinner === 'sunny' ? 'Mostly sunny' : cloudWinner === 'cloudy' ? 'Mostly cloudy' : 'Partly cloudy'} · predominant daylight sky`;
  const instants = daylight.map(h => Date.parse(h.at));
  const complete = daylight.length >= (remainingWindow ? 1 : 4) && hours.every(h => typeof h.isDay === 'boolean')
    && daylight.every(h => finite(h.precipIn) && h.precipIn >= 0)
    && instants.every((at, i) => Number.isFinite(at) && (!i || at - instants[i-1] === 3600000));
  if (!complete) {
    const fallback = sky.basis === 'unavailable' ? forecastCondition({...row, hours: undefined, ...(remainingNight ? {isDay: false} : {})}) : sky;
    return {...fallback, label: `${fallback.label} · precipitation timing unavailable`};
  }
  const depths = daylight.map(h => h.precipIn * 25.4);
  const total = depths.reduce((sum, depth) => sum + depth, 0);
  const wet = depths.map(depth => depth + 1e-9 >= 0.1);
  if (total + 1e-9 >= 1 && cloudsKnown) {
    const conditions = daylight.map((h, i) => wet[i] ? 'wet' : bucket(h.cloudPct));
    const winner = majority(conditions);
    if (winner === 'wet') return {icon: 'mdi:weather-rainy', label: 'Precipitation through most daylight periods · type unspecified', color: CONDITION_COLORS.rain, basis: 'daylight-precipitation'};
    if (!winner && wet.filter(Boolean).length >= daylight.length / 4) return {icon: 'mdi:weather-partly-rainy', label: 'Mixed sky and precipitation during daylight · type unspecified', color: CONDITION_COLORS.rain, basis: 'daylight-mixed'};
    if (winner) {
      const condition = forecastCondition({cloudPct: {sunny: 0, cloudy: 100, partly: 50}[winner], isDay: true});
      condition.label = `${winner === 'sunny' ? 'Mostly sunny' : winner === 'cloudy' ? 'Mostly cloudy' : 'Partly cloudy'} · predominant daylight conditions; brief precipitation`;
      return condition;
    }
  }
  if (total + 1e-9 >= 1 && wet.filter(Boolean).length > daylight.length / 2) return {icon: 'mdi:weather-rainy', label: 'Precipitation through most daylight periods · type unspecified', color: CONDITION_COLORS.rain, basis: 'daylight-precipitation'};
  const dailyDepth = finite(row.precipSumIn) ? row.precipSumIn * 25.4 : null;
  const note = dailyDepth >= 1 && total < dailyDepth / 2 ? 'precipitation mainly outside daylight'
    : total >= minimumDisplayedDepthIn * 25.4 ? 'brief/light precipitation' : '';
  return {...sky, label: note ? `${sky.label} · ${note}` : sky.label};
}

/** Probabilities and depths have distinct dimensions; keep their axes distinct. */
export function precipitationMetric(hours) {
  const probability = hours.some(h => finite(h.precipPct));
  const values = hours.map(h => (probability ? h.precipPct : h.precipIn) ?? null);
  const displayValues = values.map(v => !probability && finite(v) && v < 0.01 ? null : v);
  return { probability, unit: probability ? '%' : 'in', values, displayValues,
    hasValues: displayValues.some(v => finite(v) && v > 0), max: probability ? 100 : Math.max(0.01, ...values.filter(finite)),
    format: value => !finite(value) ? '—' : probability ? value > 0 && value < 0.5 ? '<1%' : `${Math.round(value)}%`
      : value > 0 && value < 0.005 ? '<0.01 in' : `${value.toFixed(2)} in` };
}
