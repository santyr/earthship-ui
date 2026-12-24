// Read only filtered systemd journal JSON. Never print an input line or a peer.
import { readSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { createReaderCounts } from '../src/server/readerCounts.js'

function emptyTotals() {
  let totals
  createReaderCounts({ emit: event => { totals = event.totals } }).close()
  return totals
}

function check(valid) {
  if (!valid) throw Error('Invalid or inconsistent reader counter evidence')
}
function integer(value) {
  check(Number.isSafeInteger(value) && value >= 0)
  return value
}
function stamp(value) {
  check(typeof value === 'string' && /^\d+$/.test(value))
  return integer(Number(value))
}
function fields(value, expected) {
  check(value && typeof value === 'object' && !Array.isArray(value) &&
    Object.keys(value).length === expected.length && expected.every(key => Object.hasOwn(value, key)))
}

export function review(rows) {
  const latestTotals = emptyTotals(), betweenSnapshots = emptyTotals()
  const additional = ['batteryPerformance', 'capturedPvPerformance', 'chronological',
    'weatherCapabilities', 'weatherMarginals', 'weatherRainShadow', 'weatherSensitivity']
  const current = Object.keys(latestTotals)
  const journals = ['adviceFeedback', 'adviceState']
  const v2 = current.filter(key => !journals.includes(key))
  let hasJournal = false, adviceJournalObservedMs = 0
  const original = v2.filter(key => !additional.includes(key))
  let hasCurrent = false, supplementalObservedMs = 0
  const processes = new Map()
  let observedMs = 0, samples = 0
  for (const row of rows) {
    check(++samples <= 8192 && row._SYSTEMD_USER_UNIT === 'earthship-ui.service')
    const id = row._SYSTEMD_INVOCATION_ID
    for (const token of [id, row._BOOT_ID]) check(typeof token === 'string' && /^[0-9a-f]{32}$/.test(token))
    const pid = stamp(row._PID), monotonic = stamp(row.__MONOTONIC_TIMESTAMP)
    const at = new Date(stamp(row.__REALTIME_TIMESTAMP) / 1000).toISOString()
    const value = JSON.parse(row.MESSAGE)
    fields(value, ['event', 'elapsedMs', 'final', 'totals'])
    const journal = value.event === 'earthship_reader_counts_v3'
    const extended = journal || value.event === 'earthship_reader_counts_v2'
    check((extended || value.event === 'earthship_reader_counts_v1') && typeof value.final === 'boolean')
    const keys = journal ? current : extended ? v2 : original
    if (journal) hasJournal = true
    if (extended) hasCurrent = true
    const elapsed = integer(value.elapsedMs)
    fields(value.totals, keys)
    const prev = processes.get(id)
    if (prev) {
      check(prev.summary.event === value.event && !prev.summary.final && prev.boot === row._BOOT_ID && prev.pid === pid &&
        monotonic >= prev.monotonic && elapsed >= prev.summary.lastElapsedMs)
      const span = elapsed - prev.summary.lastElapsedMs
      observedMs = integer(observedMs + span)
      if (extended) supplementalObservedMs += span
      if (journal) adviceJournalObservedMs += span
    }
    for (const key of keys) {
      const peers = Object.keys(latestTotals[key])
      fields(value.totals[key], peers)
      for (const peer of peers) {
        const count = integer(value.totals[key][peer])
        const delta = integer(count - (prev?.totals[key][peer] ?? 0))
        latestTotals[key][peer] = integer(latestTotals[key][peer] + delta)
        if (prev) betweenSnapshots[key][peer] = integer(betweenSnapshots[key][peer] + delta)
      }
    }
    const summary = prev?.summary ?? { id, event: value.event, firstAt: at, firstElapsedMs: elapsed, samples: 0 }
    summary.samples++
    Object.assign(summary, { lastAt: at, lastElapsedMs: elapsed, final: value.final })
    processes.set(id, { summary, boot: row._BOOT_ID, pid, monotonic, totals: value.totals })
  }
  check(samples > 0)
  if (!hasCurrent) for (const key of additional) {
    delete latestTotals[key]
    delete betweenSnapshots[key]
  }
  if (!hasJournal) for (const key of journals) {
    delete latestTotals[key]
    delete betweenSnapshots[key]
  }
  return { samples, observedMs, supplementalObservedMs,
    ...(hasJournal ? { adviceJournalObservedMs } : {}), invocations: Array.from(processes.values(), p => p.summary),
    latestTotals, betweenSnapshots }
}

function* journal() {
  const buffer = Buffer.alloc(16384)
  let pending = ''
  while (true) {
    const bytes = readSync(0, buffer, 0, buffer.length)
    if (!bytes) break
    // Journal fields used by the reducer are ASCII. Preserve byte boundaries.
    const lines = (pending + buffer.toString('latin1', 0, bytes)).split('\n')
    pending = lines.pop()
    check(pending.length <= 16384)
    for (const line of lines) {
      check(line.length <= 16384)
      yield JSON.parse(line)
    }
  }
  if (pending) yield JSON.parse(pending)
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    console.log(JSON.stringify(review(journal())))
  } catch {
    console.error('Reader review failed. Check the filtered journal format, ordering and input bounds.')
    process.exitCode = 1
  }
}
