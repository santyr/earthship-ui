// Bounded explicit preview interaction transport. Display state comes exclusively
// from the shared presentation scope; acknowledgements never synthesize positions.
export function createShadePreviewTransport({ fetchImpl = fetch } = {}) {
  let closed = false, active = null
  const queue = []
  async function drain() {
    if (closed || active || !queue.length) return
    const job = queue.shift(), controller = new AbortController()
    active = { controller, job }
    const timer = setTimeout(() => controller.abort(), 6000); timer.unref?.()
    controller.signal.addEventListener('abort', () => clearTimeout(timer), { once: true })
    let reader
    try {
      const response = await fetchImpl('/api/shades-preview', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ targetId: job.targetId, openPercent: job.openPercent }), cache: 'no-store', signal: controller.signal })
      if (!response.ok || !response.body || Number(response.headers.get('content-length')) > 1024) throw Error('Preview unavailable')
      reader = response.body.getReader(); let bytes = 0, text = ''; const decoder = new TextDecoder()
      while (true) { const { done, value } = await reader.read(); if (done) break; bytes += value.byteLength; if (bytes > 1024) throw Error('Preview acknowledgement exceeds bound'); text += decoder.decode(value, { stream: true }) }
      const ack = JSON.parse(text + decoder.decode())
      if (closed || controller.signal.aborted || ack.schema !== 'earthship-shade-preview-ack/v1' || !Number.isSafeInteger(ack.revision)) throw Error('Preview response unavailable')
      job.resolve(true)
    } catch { job.resolve(false) }
    finally {  controller.abort(); void reader?.cancel().catch(() => {}); reader?.releaseLock(); active = null; void drain() }
  }
  function reset() { active?.controller.abort(); for (const job of queue.splice(0)) job.resolve(false) }
  return {
    submit(targetId, openPercent) {
      if (closed || queue.length + Number(Boolean(active)) >= 8) return Promise.resolve(false)
      return new Promise(resolve => { queue.push({ targetId, openPercent, resolve }); void drain() })
    },
    reset,
    close() { closed = true; reset() },
    get statistics() { return { active: Boolean(active), queued: queue.length, closed } },
  }
}
