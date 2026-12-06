import { createManualShadeInteractions } from './manualInteractions.js'
import { createManualShadeHttp } from './manualHttp.js'
import { createPresentationSnapshots } from '../presentation/snapshots.js'
import { createPresentationHttp } from '../presentation/http.js'
import { createEnergyForecastProducer } from '../presentation/energyForecast.js'
import { createShadeScreenSource, createAcquiredShadePresentation } from './screenSource.js'
export function shadeScreenPlugin({ installation, preview, owner = null, upstream, authorization, fetchImpl = fetch }) {
  const snapshots = createPresentationSnapshots({ maxScopes: 1, maxBytes: 65536, maxSubscribers: 32 })
  const reader = createShadeScreenSource({ installation, upstream, authorization, fetchImpl })
  const producer = createEnergyForecastProducer({ reader, snapshots, scope: 'shades', pollMs: 5000,
    projectPresentation: createAcquiredShadePresentation({ preview }) })
  const http = createPresentationHttp({ snapshots, scopes: ['shades'], maxStreams: 32 })
  const interactions = createManualShadeInteractions({ owner, installation, currentStates: () => reader.peek(),
    readStates: async () => { await reader.read(); return reader.peek() } })
  const manualHttp = createManualShadeHttp({ interactions, authenticate: value => owner?.authenticateManual(value) })
  let stopPreview, closed = false
  const close = () => { if (closed) return; closed = true; stopPreview?.(); manualHttp.close(); interactions.close(); http.close(); producer.close(); reader.close(); snapshots.close() }
  return { name: 'shade-screen-presentation', presentationSources: new Map([['shades', snapshots]]), closeBundle: close,
    configureServer(server) {
      server.middlewares.use(manualHttp.middleware)
      server.middlewares.use((req, res, next) => {
        if (!/^\/api\/presentation\/v1\/shades(?:\/events)?(?:\?|$)/.test(req.url ?? '')) return next()
        return http.middleware(req, res, next)
      })
      stopPreview = preview.subscribe(() => producer.reproject())
      void producer.start(); server.httpServer?.once('close', close)
    },
  }
}
