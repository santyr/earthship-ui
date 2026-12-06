const BASE = '/api/controls/v1'
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
function body(req, signal, maxBytes) {
  return new Promise((resolve, reject) => {
    const chunks = []; let bytes = 0, done = false
    const finish = (error, value) => {
      if (done) return
      done = true; clearTimeout(timer); req.off('data', data); req.off('end', end); req.off('error', fail); req.off('aborted', fail); signal.removeEventListener('abort', fail)
      if (error) { req.pause?.(); reject(error) } else resolve(value)
    }
    const fail = () => finish(Error('Request body unavailable'))
    const data = chunk => { bytes += chunk.length; if (bytes > maxBytes) finish(Error('Request body exceeds bound')); else chunks.push(chunk) }
    const end = () => { try { finish(null, JSON.parse(Buffer.concat(chunks).toString('utf8'))) } catch { finish(Error('Invalid JSON request')) } }
    const timer = setTimeout(fail, 5000); timer.unref?.()
    req.on('data', data); req.once('end', end); req.once('error', fail); req.once('aborted', fail); signal.addEventListener('abort', fail, { once: true })
    if (signal.aborted) fail()
  })
}
export function createControlInteractionHttp({ owner, presentation }) {
  const active = new Set()
  let closed = false
  async function middleware(req, res, next) {
    if (!(req.url ?? '').startsWith(BASE + '/') && req.url !== BASE) return next()
    res.setHeader('Cache-Control', 'no-store'); res.setHeader('Content-Type', 'application/json; charset=utf-8')
    const reply = (status, data) => {
      if (closed || res.destroyed || res.writableEnded) return
      const wire = JSON.stringify(data)
      if (Buffer.byteLength(wire) > 32768) { res.statusCode = 503; res.end('{"error":"Control response unavailable"}'); return }
      res.statusCode = status; res.end(wire)
    }
    if (closed || active.size >= 16) { res.statusCode = 503; res.end('{"error":"Control request capacity unavailable"}'); return }
    const pathname = (req.url ?? '').split('?')[0], id = pathname.slice((BASE + '/tickets/').length)
    const view = pathname === BASE + '/view' && typeof presentation === 'function'
    const maxBodyBytes = view ? 2048 : 1024
    const prepare = pathname === BASE + '/prepare', submit = pathname === BASE + '/submit', read = pathname.startsWith(BASE + '/tickets/') && UUID.test(id)
    if (req.url.length > 256 || req.url.includes('?') || !(prepare || submit || read || view)) { reply(404, { error: 'Unknown control endpoint' }); return }
    if (req.method !== (read ? 'GET' : 'POST')) { res.setHeader('Allow', read ? 'GET' : 'POST'); reply(405, { error: 'Method not allowed' }); return }
    if (!read && (!/^application\/json(?:;|$)/i.test(req.headers['content-type'] ?? '') || Number(req.headers['content-length']) > maxBodyBytes)) {
      res.setHeader('Connection', 'close'); reply(400, { error: 'Bounded JSON request required' }); return
    }
    const controller = new AbortController(), entry = { res, controller }
    active.add(entry)
    const disconnected = () => controller.abort()
    res.once('close', disconnected)
    // Closing an HTTP response cannot cancel/retry a request already owned by
    // equipment. Keep the admission slot until its operation actually settles.
    const timeout = setTimeout(() => { reply(504, { error: 'Control response unavailable; query the same ticket' }); controller.abort() }, 45000); timeout.unref?.()
    try {
      if (read) { reply(200, owner.read(id)); return }
      let input
      try { input = await body(req, controller.signal, maxBodyBytes) } catch { res.setHeader('Connection', 'close'); reply(400, { error: 'Invalid bounded JSON request' }); return }
      if (view) {
        if (!input || Array.isArray(input) || Object.keys(input).length !== 1 || !Array.isArray(input.ticketIds) || input.ticketIds.length > 32
          || new Set(input.ticketIds).size !== input.ticketIds.length || input.ticketIds.some(id => typeof id !== 'string' || !UUID.test(id))) { reply(400, { error: 'Invalid control view request' }); return }
        if (!controller.signal.aborted && !closed) reply(200, presentation(input.ticketIds))
        return
      }
      const field = prepare ? 'controlId' : 'ticketId'
      if (!input || Array.isArray(input) || Object.keys(input).length !== (prepare ? 2 : 1) || typeof input[field] !== 'string'
        || (prepare ? !/^[a-zA-Z][a-zA-Z0-9]{0,31}$/.test(input.controlId) || typeof input.commandContract !== 'string' || !/^[a-f0-9]{64}$/.test(input.commandContract) : !UUID.test(input.ticketId))) { reply(400, { error: 'Invalid interaction request' }); return }
      if (controller.signal.aborted || closed) return
      const result = prepare ? await owner.prepare(input.controlId, input.commandContract) : await owner.submit(input.ticketId)
      reply(200, result)
    } catch {
      reply(read ? 404 : 409, { error: read ? 'Interaction ticket unavailable' : 'Interaction response unavailable; check the existing ticket' })
    } finally {
      clearTimeout(timeout); res.off('close', disconnected); active.delete(entry)
    }
  }
  return { middleware, close() { if (closed) return; closed = true; for (const entry of active) { entry.controller.abort(); entry.res.destroy() } },
    get statistics() { return { active: active.size, closed } } }
}
