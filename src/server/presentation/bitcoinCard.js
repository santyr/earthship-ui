import { createHash } from 'node:crypto'
import { bitcoinReceiptState, BITCOIN_RECEIPT_MAX_AGE_MS } from '../../lib/ui/bitcoinReceipt.js'
import { bitcoinStateColor } from '../../lib/ui/homeCardState.js'
import { num } from '../../lib/openhab/values.js'

export const BITCOIN_CARD_ITEMS = ['BTC_USD_Price', 'BTC_Price_24h_PercentChange', 'BTC_Output_Receipt_JSON']
const overviewNumber = value => typeof value === 'string' && value.trim() && Number.isFinite(Number(value)) ? Number(value) : null

export function prepareBitcoinCard(states, nowMs = Date.now()) {
  const price = num(states.BTC_USD_Price), change = num(states.BTC_Price_24h_PercentChange)
  const raw = states.BTC_Output_Receipt_JSON
  const feed = bitcoinReceiptState(raw, price, nowMs)
  const receipt = feed.status !== 'unknown' ? JSON.parse(raw) : null
  const deadline = receipt ? receipt.receivedAt + BITCOIN_RECEIPT_MAX_AGE_MS : Infinity
  const overviewPrice = overviewNumber(states.BTC_USD_Price), overviewChange = overviewNumber(states.BTC_Price_24h_PercentChange)
  const direction = Math.sign(overviewChange ?? 0)
  const title = direction === 0 ? 'BTC' : `${direction > 0 ? '▲' : '▼'}${Math.abs(overviewChange).toFixed(1)}%`
  return { data: { priceLabel: price === null ? '—' : `$${Math.round(price).toLocaleString('en-US')}`,
    changeLabel: change === null ? '—' : `${change >= 0 ? '+' : ''}${change.toFixed(2)}%`,
    changeColor: bitcoinStateColor(change), feed, overviewBitcoin: {
      priceLabel: overviewPrice === null ? '—' : `${overviewPrice.toFixed(0)} USD`,
      title, iconColor: direction > 0 ? 'green' : direction < 0 ? 'red' : '#F7931A', feed,
    } },
    nextEvaluationAt: deadline > nowMs ? deadline : Infinity,
    provenance: { receiptAt: receipt ? new Date(receipt.receivedAt).toISOString() : null,
      receiptSha256: typeof raw === 'string' && raw.length <= 512 ? createHash('sha256').update(raw).digest('hex') : null,
      clockMeaning: 'local output receipt, not provider quote time' } }
}

export function createBitcoinCardProducer({ reader, snapshots, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  const scope = 'bitcoin-card'
  let running = false, pending = null, poll = null, evaluation = null, latest = null, generation
  const later = (fn, delay) => { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  function withdraw() { latest = null; cancel(evaluation); evaluation = null; snapshots.unavailable(scope, 'source-unavailable', generation) }
  function project() {
    cancel(evaluation); evaluation = null
    if (!running || !latest) return
    const at = now(), lease = latest.acquiredAt + 30000
    if (at >= lease) { withdraw(); return }
    try {
      const result = prepareBitcoinCard(latest.states, at), deadline = Math.min(lease, result.nextEvaluationAt)
      snapshots.publish(scope, { data: result.data, provenance: { ...result.provenance, acquisition: latest.acquisition }, validUntil: new Date(deadline).toISOString() }, generation)
      evaluation = later(project, Math.max(1, deadline - now()))
    } catch { withdraw() }
  }
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    cancel(poll); poll = null; generation = snapshots.begin(scope)
    pending = Promise.resolve().then(async () => {
      try {
        const states = {}, clocks = [], acquisition = {}
        for (const name of BITCOIN_CARD_ITEMS) {
          if (!running) return
          try {
            const result = await reader.read(name)
            if (typeof result.state !== 'string' || result.state.length > (name === 'BTC_Output_Receipt_JSON' ? 512 : 128)
                || !Number.isFinite(result.acquiredAt) || result.acquiredAt > now()) throw Error('Invalid Bitcoin input')
            states[name] = result.state; clocks.push(result.acquiredAt)
            acquisition[name] = new Date(result.acquiredAt).toISOString()
          } catch { acquisition[name] = null }
        }
        if (!running) return
        if (!clocks.length) { withdraw(); return }
        latest = { states, acquiredAt: Math.min(...clocks), acquisition }; project()
      } catch { if (running) withdraw() }
      finally { pending = null; if (running) poll = later(() => { poll = null; void refresh() }, 15000) }
    })
    return pending
  }
  return { start() { if (running) return pending ?? Promise.resolve(); running = true; return refresh() }, refresh,
    close() { running = false; latest = null; cancel(poll); cancel(evaluation); poll = evaluation = null },
    get statistics() { return { running, pending: Boolean(pending), timers: Number(poll !== null) + Number(evaluation !== null) } } }
}
