import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { createProductionServer } from '../src/server/productionServer.js'
import { openhabProxyAuthorization } from '../src/lib/openhab/proxyPolicy.js'

const port = Number(process.env.PORT || 5190)
if (!Number.isInteger(port) || port < 1 || port > 65535) throw Error('Invalid production port')
const token = process.env.OPENHAB_TOKEN?.trim()
const runtime = await createProductionServer({
  distDirectory: resolve(process.env.EARTHSHIP_DIST_DIRECTORY || fileURLToPath(new URL('../dist', import.meta.url))),
  upstream: process.env.OPENHAB_PROXY_TARGET || 'http://ogsatoth:8080',
  authorization: token ? openhabProxyAuthorization(token) : null,
  profilePath: process.env.EARTHSHIP_SHADE_OWNER_PROFILE,
  releaseMode: process.env.RELEASE_MODE || 'maintenance',
})
async function shutdown() {
  try { await runtime.close() } catch { process.exitCode = 1 }
}
process.once('SIGTERM', shutdown)
process.once('SIGINT', shutdown)
try {
  await new Promise((resolve, reject) => {
    runtime.server.once('error', reject)
    runtime.server.listen(port, process.env.HOST || '0.0.0.0', resolve)
  })
  console.log(JSON.stringify({ event: 'earthship_production_listening', port, releaseMode: runtime.releaseMode }))
} catch (error) { await shutdown(); throw error }
