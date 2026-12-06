import { isAllowedProxyRequest } from '../../lib/openhab/proxyPolicy.js'

// Single-shot bounded transport for explicit admitted interactions. An HTTP
// response acknowledges only the POST; owner result Items establish completion.
export function createControlCommandClient({ upstream, authorization, releaseMode = 'maintenance', fetchImpl = fetch,
  timeoutMs = 10000, maxConcurrent = 8, schedule = setTimeout, cancel = clearTimeout } = {}) {
  const origin = new URL(upstream)
  if (!['http:', 'https:'].includes(origin.protocol) || origin.username || origin.password || origin.pathname !== '/' || origin.search || origin.hash) throw Error('OpenHAB origin required')
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 10000 || !Number.isInteger(maxConcurrent) || maxConcurrent < 1 || maxConcurrent > 8) throw Error('Invalid command transport bound')
  const active = new Set()
  let closed = false
  return {
    async sendCommand(name, value, { signal } = {}) {
      if (typeof name !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]{0,127}$/.test(name)
        || !isAllowedProxyRequest('POST', '/rest/items/' + name, releaseMode, { ticketed: true })) throw Error(`sendCommand ${typeof name === 'string' ? name : 'invalid'} 403`)
      if (typeof value !== 'string' || Buffer.byteLength(value) > 4096) throw Error(`sendCommand ${name} 413`)
      if (closed || active.size >= maxConcurrent) throw Error('Command transport unavailable')
      const controller = new AbortController(), abort = () => controller.abort()
      if (signal?.aborted) throw Error('Command transport cancelled')
      signal?.addEventListener('abort', abort, { once: true })
      const timer = schedule(abort, timeoutMs); timer?.unref?.()
      active.add(controller)
      let response
      try {
        response = await fetchImpl(new URL('/rest/items/' + name, origin), { method: 'POST', body: value, signal: controller.signal, redirect: 'error',
          headers: { 'Content-Type': 'text/plain', ...(authorization ? { Authorization: authorization } : {}) } })
        if (!response.ok) throw Error(`sendCommand ${name} ${response.status}`)
      } finally {
        // Never retain or parse an unbounded POST response body.
        void response?.body?.cancel().catch(() => {})
        controller.abort(); active.delete(controller); cancel(timer); signal?.removeEventListener('abort', abort)
      }
    },
    close() { closed = true; for (const controller of active) controller.abort() },
    get statistics() { return { active: active.size, closed } },
  }
}
