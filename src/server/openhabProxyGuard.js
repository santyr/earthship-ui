import { isAllowedProxyRequest, isThingsGetPath, sanitizeThingsResponse } from '../lib/openhab/proxyPolicy.js'

function decodedPath(rawUrl) {
  try {
    return decodeURIComponent(new URL(rawUrl, 'http://earthship-ui.local').pathname)
  } catch {
    return null
  }
}

export function openhabProxyGuard(releaseMode, upstream, authorization) {
  return {
    name: 'earthship-openhab-proxy-guard',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (!req.url?.startsWith('/rest')) return next()
        if (!isAllowedProxyRequest(req.method, req.url, releaseMode)) {
          res.statusCode = 403
          res.setHeader('Content-Type', 'application/json; charset=utf-8')
          res.end(JSON.stringify({ error: 'OpenHAB request blocked by household proxy policy' }))
          return
        }

        // GET /rest/things* is never proxied raw: fetch upstream server-side
        // and return only the {UID,label,statusInfo} projection so binding
        // configuration (plaintext device credentials) never reaches a client.
        const path = decodedPath(req.url)
        if (String(req.method).toUpperCase() === 'GET' && path && isThingsGetPath(path)) {
          const headers = authorization ? { Authorization: authorization } : {}
          fetch(`${upstream}${req.url}`, { headers })
            .then(async (upstreamResponse) => {
              if (!upstreamResponse.ok) throw new Error(`upstream ${upstreamResponse.status}`)
              const sanitized = sanitizeThingsResponse(await upstreamResponse.json())
              res.statusCode = 200
              res.setHeader('Content-Type', 'application/json; charset=utf-8')
              res.end(JSON.stringify(sanitized))
            })
            .catch(() => {
              res.statusCode = 502
              res.setHeader('Content-Type', 'application/json; charset=utf-8')
              res.end(JSON.stringify({ error: 'OpenHAB things fetch failed' }))
            })
          return
        }

        return next()
      })
    },
  }
}

