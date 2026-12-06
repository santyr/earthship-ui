// Connect-compatible subset used by the existing household middleware. No
// transformation, dependency scanning or development server runs in this host.
export function createMiddlewareStack() {
  const layers = []
  function use(prefix, handler) {
    if (typeof prefix === 'function') { handler = prefix; prefix = '/' }
    if (typeof handler !== 'function' || typeof prefix !== 'string' || !prefix.startsWith('/')) {
      throw new TypeError('Expected an absolute mount path and middleware function')
    }
    layers.push({ prefix: prefix === '/' ? '' : prefix.replace(/\/$/, ''), handler })
    return stack
  }
  function stack(req, res, terminal = defaultTerminal) {
    req.originalUrl ??= req.url
    let index = 0
    function dispatch(error) {
      if (res.writableEnded || res.destroyed) return
      if (error) return terminal(error, req, res)
      const layer = layers[index++]
      if (!layer) return terminal(null, req, res)
      const original = req.url || '/'
      const pathname = original.split('?')[0]
      if (layer.prefix && pathname !== layer.prefix && !pathname.startsWith(layer.prefix + '/')) return dispatch()
      if (layer.prefix) {
        req.url = original.slice(layer.prefix.length) || '/'
        if (req.url.startsWith('?')) req.url = '/' + req.url
      }
      let advanced = false
      function next(failure) {
        if (advanced) return
        advanced = true
        req.url = original
        dispatch(failure)
      }
      try {
        const result = layer.handler(req, res, next)
        if (result && typeof result.then === 'function') result.catch(next)
      } catch (failure) { next(failure) }
    }
    dispatch()
  }
  stack.use = use
  return stack
}

function defaultTerminal(error, _req, res) {
  if (res.headersSent) { res.destroy(); return }
  res.statusCode = error ? 500 : 404
  res.setHeader('Content-Type', 'application/json; charset=utf-8')
  res.end(JSON.stringify({ error: error ? 'Household request failed' : 'Not found' }))
}

// Run the lifecycle required by the existing endpoint owners, including shade
// private-root validation before mounting any handler. The caller supplies only
// production served roots in config; repository/source roots are never served.
export async function attachHouseholdMiddleware({ plugins, config, middlewares, httpServer }) {
  const server = { config, middlewares, httpServer }
  const after = []
  let closed = false
  async function close() {
    if (closed) return
    closed = true
    const results = await Promise.allSettled(plugins.map(plugin => Promise.resolve().then(() => plugin.closeBundle?.())))
    const failures = results.filter(result => result.status === 'rejected')
    if (failures.length) throw new AggregateError(failures.map(result => result.reason), 'Household middleware shutdown failed')
  }
  try {
    for (const plugin of plugins) await plugin.configResolved?.(config)
    for (const plugin of plugins) {
      const callback = await plugin.configureServer?.(server)
      if (typeof callback === 'function') after.push(callback)
    }
    for (const callback of after) await callback()
  } catch (error) {
    await close().catch(() => {})
    throw error
  }
  // Existing owners also register their own server-close cleanup.
  httpServer.once('close', () => { void close().catch(error => httpServer.emit('middlewareCloseError', error)) })
  return { close }
}
