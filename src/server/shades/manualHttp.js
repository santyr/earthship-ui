const BASE = '/api/shades-interactions/v1'
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
function readBody(req, signal) {
  return new Promise((resolve, reject) => {
    const chunks = []; let bytes = 0, done = false
    const finish = (error, value) => {
      if (done) return
      done = true; clearTimeout(timer)
      req.off('data', data); req.off('end', end); req.off('error', fail); req.off('aborted', fail); signal.removeEventListener('abort', fail)
      if (error) { req.pause(); reject(error) } else resolve(value)
    }
    const fail = () => finish(Error('Body unavailable'))
    const data = chunk => { bytes += chunk.length; if (bytes > 1024) fail(); else chunks.push(chunk) }
    const end = () => { try { finish(null, JSON.parse(Buffer.concat(chunks).toString('utf8'))) } catch { fail() } }
    const timer = setTimeout(fail, 5000); timer.unref?.()
    req.on('data', data); req.once('end', end); req.once('error', fail); req.once('aborted', fail); signal.addEventListener('abort', fail, { once: true })
    if (signal.aborted) fail()
  })
}
// Same manual authentication/origin boundary as the existing execution endpoint.
// STOP has separate HTTP admission as well as separate execution-owner capacity.
export function createManualShadeHttp({ interactions, authenticate }) {
  const ordinary = new Set(), priority = new Set()
  let closed = false
  async function middleware(req, res, next) {
    if (req.url !== BASE && !(req.url ?? '').startsWith(BASE + '/')) return next()
    res.setHeader('Content-Type', 'application/json; charset=utf-8'); res.setHeader('Cache-Control', 'no-store')
    const reply = (status, data) => {
      if (res.destroyed || res.writableEnded) return
      const wire = JSON.stringify(data)
      if (Buffer.byteLength(wire) > 32768) { res.statusCode = 503; res.end('{"error":"manual_presentation_unavailable"}'); return }
      if (status === 401) res.setHeader('WWW-Authenticate', 'Basic realm="Shade manual owner"')
      res.statusCode = status; res.end(wire)
    }
    const path = (req.url ?? '').slice(BASE.length), stopOnly = path.startsWith('/stop/')
    const prepare = path === '/prepare' || path === '/stop/prepare', submit = path === '/submit' || path === '/stop/submit'
    const read = path === '/view'
    if (req.url.length > 256 || !(prepare || submit || read)) { reply(404, { error: 'manual_endpoint_unavailable' }); return }
    if (req.method !== 'POST') { res.setHeader('Allow', 'POST'); reply(405, { error: 'method_not_allowed' }); return }
    let same = false
    try { const origin = new URL(req.headers.origin); same = origin.host === req.headers.host && origin.protocol === (req.socket?.encrypted === true ? 'https:' : 'http:') } catch {}
    const loopback = ['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(req.socket?.remoteAddress)
    if (!same || (!loopback && req.socket?.encrypted !== true) || req.headers['content-type']?.split(';')[0] !== 'application/json') { reply(403, { error: 'manual_request_forbidden' }); return }
    const authority = authenticate(req.headers.authorization)
    if (!authority) { reply(401, { error: 'manual_authentication_required' }); return }
    const active = stopOnly ? priority : ordinary
    if (closed || active.size >= (stopOnly ? 8 : 16)) { reply(503, { error: 'manual_capacity_unavailable' }); return }
    if (Number(req.headers['content-length']) > 1024) { res.setHeader('Connection', 'close'); reply(413, { error: 'manual_body_too_large' }); return }
    const controller = new AbortController(), entry = { res, controller }
    active.add(entry)
    const disconnected = () => controller.abort()
    res.once('close', disconnected)
    const timeout = setTimeout(() => { reply(504, { error: 'manual_response_unknown_check_same_ticket' }); controller.abort() }, 45000); timeout.unref?.()
    try {
      let input
      try { input = await readBody(req, controller.signal) } catch { res.setHeader('Connection', 'close'); reply(400, { error: 'invalid_manual_body' }); return }
      if (controller.signal.aborted || closed) return
      if ((submit || read) && (!input || Array.isArray(input) || Object.keys(input).join(',') !== 'ticketId' || !UUID.test(input.ticketId))) { reply(400, { error: 'invalid_manual_ticket' }); return }
      if (prepare && stopOnly && input?.command !== 'STOP') { reply(400, { error: 'manual_stop_required' }); return }
      reply(200, prepare ? interactions.prepare(input, authority) : read ? await interactions.read(input.ticketId, authority) : await interactions.submit(input.ticketId, authority, { stopOnly }))
    } catch (error) {
      reply([400,401,404,409,503].includes(error.status) ? error.status : 503, { error: 'manual_interaction_unavailable_check_same_ticket' })
    } finally {
      // A client disconnect cannot cancel/retry equipment work or free capacity
      // while the original operation is still alive.
      clearTimeout(timeout); res.off('close', disconnected); active.delete(entry)
    }
  }
  return { middleware, close() { closed = true; for (const entry of [...ordinary, ...priority]) { entry.controller.abort(); entry.res.destroy() } },
    get statistics() { return { ordinary: ordinary.size, priority: priority.size, closed } } }
}
