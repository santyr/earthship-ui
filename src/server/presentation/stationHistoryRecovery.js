import { constants } from 'node:fs'
import { open } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { isAbsolute } from 'node:path'
import { INDOOR, OUTDOOR } from '../../lib/charts/temperatureForecast.js'

const temperatureItems = new Map([['indoor', INDOOR], ['outdoor', OUTDOOR]])
const columns = ['receivedAt', 'storedAt', 'validUntil', 'temperatureF', 'snapshotSha256', 'streamEpoch']
const sha256 = /^[0-9a-f]{64}$/
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/
const maxBytes = 524288
const maxPoints = 4096
const rowTime = row => typeof row.time === 'number' ? row.time : Date.parse(row.time)

function parsePacket(raw, digest) {
  if (!raw?.length || raw.length > maxBytes || createHash('sha256').update(raw).digest('hex') !== digest) {
    throw Error('Station history receipt does not match its registered digest')
  }
  const file = JSON.parse(raw)
  const { interval, series } = file
  const start = Date.parse(interval?.start), end = Date.parse(interval?.end)
  if (file.schema !== 'earthship-qualified-original-temperature-reconstruction/v1' ||
    interval?.item !== 'Weather_Temperature_Evidence_JSON' || !sha256.test(interval?.sourceSha256) ||
    !Number.isSafeInteger(interval?.sourceRows) || interval.sourceRows < 1 || interval.sourceRows > 10000 ||
    !Number.isFinite(start) || !Number.isFinite(end) || end <= start || end - start > 86400000 ||
    Object.keys(series ?? {}).length !== temperatureItems.size) throw Error('Invalid station history receipt')

  const items = new Map()
  let pointCount = 0
  for (const [role, item] of temperatureItems) {
    const original = series[role], quality = interval.roles?.[role]
    if (quality?.fully_covered !== true || quality.gap_count !== 0 || quality.receiptVersion !== 2 ||
      original?.originalItem !== item || original.nativeUnit !== '°F' || original.sourceClock !== 'receivedAt' ||
      original.receiptVersion !== 2 || !uuid.test(original.sensorEpoch) || original.sensorEpoch !== quality.sensorEpoch ||
      JSON.stringify(original.columns) !== JSON.stringify(columns) || !Array.isArray(original.points) ||
      original.points.length < 1 || original.points.length !== quality.distinctObservedPackets ||
      (pointCount += original.points.length) > maxPoints) throw Error('Invalid station temperature source')
    let previous = -Infinity
    const rows = original.points.map(tuple => {
      if (!Array.isArray(tuple) || tuple.length !== columns.length) throw Error('Invalid station observation')
      const [received, stored, valid, value, receipt, streamEpoch] = tuple
      const time = Date.parse(received), storedAt = Date.parse(stored), expires = Date.parse(valid)
      if (!Number.isFinite(time) || time < start || time >= end || time <= previous ||
        !Number.isFinite(storedAt) || storedAt < time || !Number.isFinite(expires) || expires <= time ||
        expires - time > 120000 || !Number.isFinite(value) || value < -40 || value > 140 ||
        !sha256.test(receipt) || !uuid.test(streamEpoch)) throw Error('Invalid station observation')
      previous = time
      return Object.freeze({ time, state: value, unit: '°F' })
    })
    items.set(item, Object.freeze(rows))
  }
  return { start, end, items, sourceSha256: interval.sourceSha256, digest }
}

async function readPacket(path, digest) {
  const handle = await open(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    const stat = await handle.stat()
    if (!stat.isFile() || stat.size < 1 || stat.size > maxBytes ||
      stat.uid !== process.getuid() || (stat.mode & 0o077) !== 0) throw Error('Private station history file required')
    const raw = Buffer.allocUnsafe(stat.size + 1)
    let length = 0
    while (length < raw.length) {
      const { bytesRead } = await handle.read(raw, length, raw.length - length, length)
      if (bytesRead === 0) break
      length += bytesRead
    }
    return parsePacket(raw.subarray(0, length), digest)
  } finally {
    await handle.close()
  }
}

export function createStationHistoryRecovery({ path, digest } = {}) {
  if (typeof path !== 'string' || !isAbsolute(path) || !sha256.test(digest)) throw Error('Explicit station history receipt required')
  let pending, closed = false
  return {
    async supplement(name, window, rows) {
      if (closed || ![INDOOR, OUTDOOR].includes(name)) return { rows }
      pending ??= readPacket(path, digest).catch(() => null)
      const receipt = await pending
      if (!receipt || closed) return { rows }
      const requestedStart = Date.parse(window.starttime), requestedEnd = Date.parse(window.endtime)
      const start = Math.max(receipt.start, requestedStart), end = Math.min(receipt.end, requestedEnd)
      if (!(start < end)) return { rows }
      const replacement = receipt.items.get(name).filter(point => point.time >= start && point.time < end)
      if (!replacement.length) return { rows }

      // The persistence service can insert a held state exactly at the start
      // of a request. It may describe scalar history from before this gap.
      const isBoundaryCarry = row => window.includeStartState && rowTime(row) === requestedStart && start === requestedStart
      // A scalar measurement within the verified interval takes precedence.
      if (rows.some(row => !Number.isFinite(rowTime(row)) || rowTime(row) >= start && rowTime(row) < end && !isBoundaryCarry(row)) ||
        rows.length + replacement.length > 300000) return { rows }
      const merged = [...rows.filter(row => !isBoundaryCarry(row)), ...replacement].sort((a, b) => rowTime(a) - rowTime(b))
      return { rows: merged, reconstruction: {
        source: 'Weather_Temperature_Evidence_JSON', sourceClock: 'receivedAt', sourceSha256: receipt.sourceSha256,
        receiptSha256: receipt.digest, starttime: new Date(start).toISOString(), endtime: new Date(end).toISOString(),
        recoveredPoints: replacement.length,
      } }
    },
    close() { closed = true; pending = null },
  }
}
