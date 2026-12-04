const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const TTL_MS = 120_000;
const MAX_PUBLICATION_AGE_MS = 180_000;
const BASIS = 'discover_bms_190_native_aux_v1';

function readBmsAuxReceipt(raw, nowMs) {
  if (typeof raw !== 'string' || new TextEncoder().encode(raw).length > 4096
      || !Number.isSafeInteger(nowMs) || nowMs <= 0) return null;
  try {
    const receipt = JSON.parse(raw);
    if (!receipt || typeof receipt !== 'object' || Array.isArray(receipt)
        || JSON.stringify(receipt) !== raw
        || Object.keys(receipt).sort().join(',') !== 'basis,fields,recordedAt,sequence,streamEpoch,version'
        || receipt.version !== 1 || receipt.basis !== BASIS
        || !UUID.test(receipt.streamEpoch)
        || !Number.isSafeInteger(receipt.sequence) || receipt.sequence <= 0
        || !Number.isSafeInteger(receipt.recordedAt)
        || receipt.recordedAt <= 0 || receipt.recordedAt > nowMs
        || nowMs - receipt.recordedAt > MAX_PUBLICATION_AGE_MS) return null;
    const fields = receipt.fields;
    if (!fields || typeof fields !== 'object' || Array.isArray(fields)
        || Object.keys(fields).sort().join(',') !== 'battery.remaining_ah,battery.temperature_raw') return null;
    return receipt;
  } catch {
    return null;
  }
}

function freshBmsAuxField(receipt, nowMs, name, minimum, maximum) {
  const field = receipt?.fields[name];
  if (!field || typeof field !== 'object' || Array.isArray(field)
      || Object.keys(field).sort().join(',') !== 'observedAt,reason,status,validUntil,value'
      || field.status !== 'valid' || field.reason !== 'ok'
      || !Number.isSafeInteger(field.observedAt)
      || !Number.isSafeInteger(field.validUntil)
      || field.observedAt <= 0 || field.observedAt > receipt.recordedAt
      || field.validUntil !== field.observedAt + TTL_MS
      || nowMs >= field.validUntil
      || !Number.isSafeInteger(field.value)
      || field.value < minimum || field.value > maximum) return null;
  return { value: field.value, observedAt: field.observedAt, recordedAt: receipt.recordedAt,
    validUntil: field.validUntil, publicationDeadline: receipt.recordedAt + MAX_PUBLICATION_AGE_MS + 1 };
}

function temperatureReading(receipt, nowMs) {
  const field = freshBmsAuxField(receipt, nowMs, 'battery.temperature_raw', 23300, 33855);
  if (!field) return null;
  const { value, ...clocks } = field;
  return { fahrenheit: (value * 0.01 - 273) * 9 / 5 + 32, ...clocks };
}

export function freshBmsAuxReadings(raw, nowMs = Date.now()) {
  const receipt = readBmsAuxReceipt(raw, nowMs);
  return { temperature: temperatureReading(receipt, nowMs),
    capacity: freshBmsAuxField(receipt, nowMs, 'battery.remaining_ah', 0, 450) };
}

export function freshBmsTemperatureReading(raw, nowMs = Date.now()) {
  return temperatureReading(readBmsAuxReceipt(raw, nowMs), nowMs);
}

export function freshBmsTemperatureF(raw, nowMs = Date.now()) {
  return freshBmsTemperatureReading(raw, nowMs)?.fahrenheit ?? null;
}
