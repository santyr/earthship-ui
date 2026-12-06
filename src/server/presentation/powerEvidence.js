// Match the existing OpenHAB Power_Evidence_JSON owner and retain the
// validity window of the requested terminal independently of the others.
const TERMINAL_LIMITS = new Map([
  ['battery.dc_power_w', [-32767, 32767]],
  ['pv.input_power_w', [0, 4294967294]],
  ['pv.output_power_w', [0, 4294967294]],
  ['inverter.ac_output_w', [0, 20000, 30000, 'inverter_output']],
])

export function readPowerTerminal(raw, name, nowMs) {
  const limits = TERMINAL_LIMITS.get(name)
  if (!limits || typeof raw !== 'string' || Buffer.byteLength(raw) > 4096) return null
  const [minimum, maximum, ttl = 120000, basis] = limits
  try {
    const row = JSON.parse(raw), field = row?.fields?.[name]
    if (JSON.stringify(row) !== raw || row.version !== 1 || (basis && row.basis !== basis) ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(row.streamEpoch) ||
      !Number.isSafeInteger(row.sequence) || row.sequence < 1 ||
      !Number.isSafeInteger(row.recordedAt) || row.recordedAt > nowMs ||
      field?.status !== 'valid' || field.reason !== 'ok' ||
      !Number.isSafeInteger(field.observedAt) || field.observedAt <= 0 || field.observedAt > row.recordedAt ||
      field.validUntil !== field.observedAt + ttl || nowMs >= field.validUntil ||
      !Number.isSafeInteger(field.watts) || field.watts < minimum || field.watts > maximum) return null
    return { watts: field.watts, observedAt: field.observedAt, validUntil: field.validUntil }
  } catch { return null }
}
