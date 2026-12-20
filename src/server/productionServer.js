import { createReaderCounts } from './readerCounts.js'
import { homedir } from 'node:os'
import { resolve } from 'node:path'
import { createTerrainDaylightReader } from '../lib/weather/terrainDaylightServer.js'
import { householdPresentationPlugin } from './presentation/plugin.js'
import { createSharedStateReader } from './presentation/sharedStateReader.js'
import { verifyBuildIdentity } from './buildIdentity.js'
import { createServer } from 'node:http'
import { isIP } from 'node:net'
import { realpath } from 'node:fs/promises'
import { createMiddlewareStack, attachHouseholdMiddleware } from './middlewareStack.js'
import { createStaticAssets } from './staticAssets.js'
import { createRestProxy } from './restProxy.js'
import { householdMiddlewarePlugins } from './householdMiddleware.js'
import { validateControlCatalog } from '../lib/controls/catalog.js'
import { resolveReleaseMode } from '../lib/releaseMode.js'

// Construct without listening. The release launcher owns address/port selection
// and must verify the built release mode before opening the household listener.
export async function createProductionServer({ emitReaderCounts, distDirectory, upstream, authorization, profilePath, releaseMode = 'maintenance', sharedStateEnabled = process.env.VITE_HOUSEHOLD_SHARED_STATE === 'true', householdStatePath, plugins: suppliedPlugins, presentationScopes = [], lastWeatherPath = suppliedPlugins ? null : resolve(homedir(), '.local/state/earthship-ui/last-weather', sharedStateEnabled ? 'shared-v1.json' : 'legacy-v1.json') }) {
  const errors = validateControlCatalog()
  if (errors.length) throw Error('Invalid control catalog: ' + errors.join('; '))
  const root = await realpath(distDirectory)
  await verifyBuildIdentity(root, releaseMode, sharedStateEnabled)
  const assets = await createStaticAssets(root)
  const mode = resolveReleaseMode(releaseMode)
  const proxy = createRestProxy({ upstream, authorization, releaseMode: mode })
  const terrainReader = suppliedPlugins ? null : createTerrainDaylightReader()
  const sharedStateReader = sharedStateEnabled ? createSharedStateReader({ path: householdStatePath }) : null
  const ownerPlugins = suppliedPlugins ?? householdMiddlewarePlugins({ releaseMode: mode, upstream, authorization, profilePath, sharedStateEnabled, householdStatePath, sharedStateReader, terrainReader })
  const presentationSources = new Map(ownerPlugins.flatMap(plugin => [...(plugin.presentationSources ?? [])]))
  const presentation = householdPresentationPlugin({ upstream, authorization, scopes: presentationScopes, presentationSources, releaseMode: mode, sharedStateEnabled, sharedStateReader, terrainReader, lastWeatherPath })
  const plugins = [...ownerPlugins, presentation]
  const middlewares = createMiddlewareStack()
  const server = createServer(middlewares)
  server.maxConnections = 256
  server.requestTimeout = 30000
  server.headersTimeout = 15000
  server.keepAliveTimeout = 5000
  const sockets = new Set()
  server.on('connection', socket => { sockets.add(socket); socket.once('close', () => sockets.delete(socket)) })
  let readers
  middlewares.use((req, res, next) => {
    let hostname
    try { hostname = new URL('http://' + req.headers.host).hostname.replace(/^\[|\]$/g, '') } catch { hostname = '' }
    if (!isIP(hostname) && !['localhost', 'ogsatoth', 'ogsatoth.local', 'ogsatoth.lan'].includes(hostname)) {
      res.statusCode = 403; res.end(); return
    }
    readers.observe(req)
    next()
  })
  let lifecycle
  try {
    lifecycle = await attachHouseholdMiddleware({ plugins, middlewares, httpServer: server, config: {
      root, publicDir: false, base: '/', server: { fs: { strict: true, allow: [root] } },
    } })
    middlewares.use(proxy.middleware)
    middlewares.use(assets)
  } catch (error) { presentation.closeBundle(); proxy.close(); throw error }
  readers = createReaderCounts({ emit: emitReaderCounts })
  let closing
  function close() {
    return closing ??= (async () => {
      readers.close()
      presentation.closeBundle()
      proxy.close()
      const stopped = server.listening ? new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve())) : Promise.resolve()
      for (const socket of sockets) socket.destroy()
      await Promise.all([stopped, lifecycle.close()])
    })()
  }
  return { server, close, presentations: presentation.snapshots, releaseMode: mode, sharedStateEnabled, servedRoot: root }
}
