import { atomicSocFreshness } from '../alerts/atomicSoc.js';
import { normalizedComms, normalizedDevicePresent } from '../alerts/batteryHealth.js';

// The numeric BMS_SOC Item is change-only and cannot establish current source
// health. Its scaled, source-bound receipt carries the current display value.
export function freshCurrentSoc(items, nowMs = Date.now()) {
  if (normalizedComms(items?.BMS_Comms_Status).toUpperCase() !== 'OK'
      || normalizedDevicePresent(items?.BMS_DevicePresent) !== true) return null;
  return atomicSocFreshness(items?.BMS_SOC_Evidence_JSON, nowMs)?.soc ?? null;
}

// Presentation-only memory. Never substitute this held reading into alerts,
// forecasts or source freshness checks, and never extend its original expiry.
export function retainSocReading(previous, items, nowMs = Date.now()) {
  if (freshCurrentSoc(items, nowMs) === null) return previous;
  const reading = atomicSocFreshness(items.BMS_SOC_Evidence_JSON, nowMs);
  if (previous && reading.recordedAt <= previous.recordedAt) return previous;
  return reading;
}
