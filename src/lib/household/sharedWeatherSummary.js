import {selectSharedWeather} from './weather.js';
import {forecastDaysFromToday} from '../weather/forecastDetail.js';
/** Presentation of the validated selected weather view; no fallback/acquisition. */
export function sharedWeatherSummary(state, nowMs) {
  const selected = selectSharedWeather(state, {nowMs});
  return {
    stateId:state?.state_id ?? null, bundleId:state?.forecast?.bundle_id ?? null,
    weatherId:selected.weatherId ?? null,
    issuedAt:state?.forecast?.weather?.origin ?? null,
    validUntil:state?.forecast?.weather?.valid_until ?? null,
    days:forecastDaysFromToday(selected,{nowMs}),
    reason:selected.status === 'ready' ? null : selected.reason,
  };
}
