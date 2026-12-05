export const FRONT_HOUSE_TEMPERATURE_SCOPE = 'front-house-temperature'
export const FRONT_HOUSE_TEMPERATURE_ITEMS = ['Earthship_Temperature', 'Earthship_Techo_TemperatureSeen']

const SOURCE_FRESHNESS_MS = 35 * 60 * 1000
const ACQUISITION_LEASE_MS = 30 * 1000

export function frontHouseTemperaturePresentation(reading, receipt, now) {
  const quantity = reading?.state
  const timestamp = receipt?.state
  if (typeof quantity !== 'string' || quantity.length > 32 ||
      typeof timestamp !== 'string' || timestamp.length > 64 ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:?\d{2})$/.test(timestamp)) return null

  const match = /^(-?\d+(?:\.\d+)?) °C$/.exec(quantity)
  if (!match) return null
  const celsius = Number(match[1])
  const sampledAt = Date.parse(timestamp)
  const acquisitions = [reading.acquiredAt, receipt.acquiredAt]
  if (!Number.isFinite(celsius) || celsius < -40 || celsius > 85 ||
      !Number.isFinite(sampledAt) || sampledAt > now ||
      acquisitions.some(at => !Number.isFinite(at) || at > now)) return null

  const sampleExpiry = sampledAt + SOURCE_FRESHNESS_MS
  const validUntil = Math.min(sampleExpiry, ...acquisitions.map(at => at + ACQUISITION_LEASE_MS))
  if (validUntil <= now) return null

  return {
    data: { temperatureLabel: `${(celsius * 1.8 + 32).toFixed(1)} °F` },
    provenance: {
      deviceId: 't-echo-1',
      item: FRONT_HOUSE_TEMPERATURE_ITEMS[0],
      sampleTimeItem: FRONT_HOUSE_TEMPERATURE_ITEMS[1],
      sampledAt: new Date(sampledAt).toISOString(),
      sourceValidUntil: new Date(sampleExpiry).toISOString(),
    },
    validUntil: new Date(validUntil).toISOString(),
  }
}
