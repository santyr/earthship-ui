import { num } from '../openhab/values.js';
import { parseSourceTimestamp } from '../openhab/timestamp.js';
import { normalizedComms, normalizedDevicePresent } from './batteryHealth.js';
import { atomicSocFreshness } from './atomicSoc.js';

export const ESSENTIAL_STALE_THRESHOLD_MS = 15 * 60000;
export const STALENESS_CHECK_INTERVAL_MS = 60000;
export const ESSENTIAL_ITEMS = Object.freeze([
  Object.freeze({ name: 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature', label: 'Outdoor temperature', route: 'home' }),
  Object.freeze({ name: 'AmbientWeatherWS2902A_IndoorSensor_Temperature', label: 'Indoor temperature', route: 'home' }),
  Object.freeze({ name: 'BMS_SOC', label: 'Battery SoC', route: 'energy' }),
]);
export const TEMPERATURE_ITEMS = Object.freeze(ESSENTIAL_ITEMS.filter(item => item.name !== 'BMS_SOC'));

export function computeStaleEssentials(evidence = {}, nowMs = Date.now(), { values = {}, ready = false, station = null } = {}) {
  if (!ready) return [];
  const stale = [];
  for (const item of ESSENTIAL_ITEMS) {
    // The server supplies its existing typed station projection. The original
    // report is not reacquired/decoded here, and these statuses never depend on
    // a browser clock or on legacy aliases continuing to receive updates.
    if (station && item.name.startsWith('AmbientWeatherWS2902A_')) {
      if (item.name.includes('IndoorSensor_Temperature') && station.outdoor.status !== 'fresh'
          && station.current[item.name] == null) continue;
      if (item.name.includes('WeatherDataWs2902a_Temperature') && station.outdoor.status !== 'fresh') {
        stale.push({ name: item.name, label: 'Local weather station', route: 'weather', severity: 'warning', unavailable: true,
          shortText: station.outdoor.status === 'partial' ? 'Some outdoor readings unavailable' : 'Local weather station unavailable',
          fullText: station.outdoor.status === 'partial' ? 'Some local station readings are unavailable; other fresh readings remain usable.'
            : 'Local station readings are unavailable or incomplete. Forecasts have their own source and freshness.' });
        continue;
      }
      if (!Number.isFinite(station.current[item.name])) {
        stale.push({ name: item.name, label: item.label, route: item.route, severity: 'warning',
          unavailable: true, fullText: `${item.label} freshness is unavailable.` });
      }
      continue;
    }
    const limit = item.thresholdMs ?? ESSENTIAL_STALE_THRESHOLD_MS;
    let timestamp;
    if (item.name === 'BMS_SOC') {
      const comms = normalizedComms(values.BMS_Comms_Status);
      if ((comms && comms.toUpperCase() !== 'OK') || normalizedDevicePresent(values.BMS_DevicePresent) === false) continue;
      // BMS_SOC is change-only. Its scaler heartbeat can advance without a
      // validated acquisition, so only the atomic source receipt proves health.
      const receipt = comms ? atomicSocFreshness(values.BMS_SOC_Evidence_JSON, nowMs) : null;
      if (receipt) continue;
      stale.push({
        name: item.name, label: item.label, route: item.route, severity: 'warning',
        unavailable: true,
        fullText: 'Battery SoC atomic acquisition evidence is unavailable or stale.',
      });
      continue;
    } else {
      const source = evidence[item.name];
      timestamp = source?.available && typeof source.state === 'string' && source.state === values[item.name] && num(source.state) !== null
        ? parseSourceTimestamp(source.lastKnown, nowMs) : null;
    }
    const unavailable = timestamp === null;
    if (!unavailable && nowMs - timestamp <= limit) continue;
    stale.push({
      name: item.name, label: item.label, route: item.route, severity: 'warning',
      ...(unavailable ? { unavailable: true } : { transitionAt: timestamp + limit }),
      fullText: unavailable ? `${item.label} freshness is unavailable.`
        : `${item.label} has not updated in over ${Math.round(limit / 60000)} minutes.`,
    });
  }
  return stale;
}
