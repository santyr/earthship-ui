import http from 'node:http'
import https from 'node:https'
import { Transform } from 'node:stream'
import { isAllowedProxyRequest, isThingsGetPath } from '../lib/openhab/proxyPolicy.js'

// Streaming transport only. Thing projections must already have been handled by
// the shared guard; they are refused here rather than ever forwarded raw.
export function createRestProxy({ upstream, authorization, releaseMode = 'maintenance', maxConnections = 64, idleTimeoutMs = 60000 }) {
  const target = new URL(upstream)
  if (!['http:', 'https:'].includes(target.protocol) || target.username || target.password || target.pathname !== '/' || target.search || target.hash) throw Error('OpenHAB origin required')
  if (!Number.isInteger(maxConnections) || maxConnections < 1 || maxConnections > 256) throw Error('Invalid proxy connection limit')
  if (!Number.isInteger(idleTimeoutMs) || idleTimeoutMs < 1 || idleTimeoutMs > 120000) throw Error('Invalid proxy timeout')
  const active = new Set()
  let closed = false
  function middleware(req, res, next) {
    if (!req.url?.startsWith('/rest')) return next()
    let pathname
    try { pathname = decodeURIComponent(new URL(req.url, target).pathname) } catch { pathname = '' }
    if (!isAllowedProxyRequest(req.method, req.url, releaseMode) || isThingsGetPath(pathname)) {
      res.statusCode = 403; res.end(); return
    }
    if (closed || active.size >= maxConnections) { res.statusCode = 503; res.setHeader('Retry-After', '5'); res.end(); return }
    const headers = {}
    for (const name of ['accept', 'content-type', 'last-event-id']) if (req.headers[name]) headers[name] = req.headers[name]
    if (authorization) headers.authorization = authorization
    const transport = target.protocol === 'https:' ? https : http
    const outgoing = transport.request({ protocol: target.protocol, hostname: target.hostname, port: target.port, method: req.method, path: req.url, headers, agent: false })
    active.add(outgoing)
    let incoming, limiter
    const cleanup = () => {
      active.delete(outgoing)
      req.off('aborted', abort); res.off('close', abort)
      if (limiter) { req.unpipe(limiter); limiter.destroy() }
    }
    const abort = () => { incoming?.destroy(); outgoing.destroy(); cleanup() }
    const fail = () => {
      if (!res.headersSent && !res.destroyed) { res.statusCode = 502; res.end('OpenHAB unavailable') }
      else res.destroy()
      abort()
    }
    outgoing.on('error', fail)
    outgoing.once('close', cleanup)
    outgoing.setTimeout(idleTimeoutMs, fail)
    req.once('aborted', abort); res.once('close', abort)
    outgoing.once('response', response => {
      incoming = response
      res.statusCode = response.statusCode
      for (const name of ['content-type', 'cache-control', 'content-length', 'etag', 'last-modified']) if (response.headers[name]) res.setHeader(name, response.headers[name])
      res.setHeader('X-Accel-Buffering', 'no')
      res.flushHeaders()
      response.on('error', fail)
      response.pipe(res)
    })
    let bytes = 0
    limiter = new Transform({ transform(chunk, _encoding, callback) {
      bytes += chunk.length
      callback(bytes > 65536 ? Error('Request body exceeds bound') : null, chunk)
    } })
    limiter.on('error', () => {
      if (!res.headersSent) { res.statusCode = 413; res.end() }
      abort()
    })
    req.pipe(limiter).pipe(outgoing)
  }
  return { middleware, close() { closed = true; for (const request of active) request.destroy(); active.clear() }, get activeConnections() { return active.size } }
}
