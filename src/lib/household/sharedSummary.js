import {sharedEnergyForecast,sharedStorageForecast,sharedThermalForecast} from './stateViews.js';
import {selectHouseholdAdvice} from './state.js';

/** One read-only presentation of the existing selected bundle, at use time. */
export function sharedSummary(state, nowMs) {
  const energy = sharedEnergyForecast(state, nowMs);
  const storage = sharedStorageForecast(state, nowMs);
  const thermal = sharedThermalForecast(state, nowMs);
  const advice = selectHouseholdAdvice(state, {nowMs});
  const minimum = storage?.points.reduce((best, point) => !best || point[1] < best[1] ? point : best, null);
  return {
    stateId: state?.state_id ?? null,
    bundleId: state?.forecast?.bundle_id ?? null,
    available: Boolean(energy || storage || thermal.state === 'ready' || advice),
    potentialPvKwh: energy?.potential24hKwh ?? null,
    capturedPvKwh: energy?.captured24hKwh ?? null,
    minimumSocPct: minimum?.[1] ?? null,
    minimumAt: minimum?.[0] ?? null,
    hallwayLowF: thermal.state === 'ready' ? thermal.hallwayLow : null,
    hallwayHighF: thermal.state === 'ready' ? thermal.hallwayHigh : null,
    suggestions: advice?.suggestions.map(row => row.text) ?? [],
    issuedAt: state?.forecast?.origin ?? null,
    validUntil: state?.forecast?.valid_until ?? null,
  };
}
