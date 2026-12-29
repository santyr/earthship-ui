import { createSharedStateReader } from './src/server/presentation/sharedStateReader.js'
import { createTerrainDaylightReader } from './src/lib/weather/terrainDaylightServer.js'
import { householdPresentationPlugin } from './src/server/presentation/plugin.js'
import { buildIdentityPlugin } from './src/server/buildIdentity.js'
import { svelteEventLifecyclePlugin } from './scripts/svelte-event-lifecycle.mjs'
import { householdMiddlewarePlugins } from './src/server/householdMiddleware.js'
import { defineConfig, loadEnv } from 'vite'
import { configDefaults } from 'vitest/config'
import { svelte } from '@sveltejs/vite-plugin-svelte'
import {
  openhabProxyAuthorization,
} from './src/lib/openhab/proxyPolicy.js'
import { validateControlCatalog } from './src/lib/controls/catalog.js'
import { fileURLToPath } from 'node:url'
import { HOUSEHOLD_FS_DENY } from './src/lib/household/observationServer.js'

// https://vite.dev/config/
// Same-origin dev proxy: the browser calls relative /rest paths (config
// openhabUrl = ''), and Vite forwards them to openHAB — avoiding the CORS
// wall a direct cross-origin browser->openHAB call hits. The household server
// uses the production server. Vite forwards SSE (/rest/events) for development.
const OPENHAB = process.env.OPENHAB_PROXY_TARGET || 'http://ogsatoth:8080'

// Timezone the console is deployed in. Tests assert local-calendar output, so
// they must run in this zone regardless of the host's own timezone.
const HOUSEHOLD_TZ = 'America/Denver'

// Bind rendering retries to a compiler-emitted chunk, including its actual hash.
// No arbitrary browser import or separate numerical implementation is introduced.
function chartRenderingTransportPlugin() {
  let reference;
  return {
    name: 'earthship-chart-rendering-transport', apply: 'build',
    buildStart() { reference = this.emitFile({ type: 'chunk', id: fileURLToPath(new URL('./src/lib/charts/echarts.js', import.meta.url)), name: 'echarts' }); },
    transform(code, id) {
      if (id.split('?')[0].endsWith('/src/lib/charts/loadEcharts.js')) {
        return code.replaceAll('__EARTHSHIP_ECHARTS_MODULE_URL__', `import.meta.ROLLUP_FILE_URL_${reference}`);
      }
    },
    resolveFileUrl({ referenceId, fileName }) { if (referenceId === reference) return JSON.stringify('/' + fileName); },
  };
}

export default defineConfig(({ mode }) => {
  const releaseMode = process.env.RELEASE_MODE || 'maintenance'
  const sharedStateEnabled = loadEnv(mode, process.cwd(), 'VITE_').VITE_HOUSEHOLD_SHARED_STATE === 'true'
  const proxyToken = process.env.OPENHAB_TOKEN?.trim()
  const proxyAuthorization = proxyToken ? openhabProxyAuthorization(proxyToken) : null
  const catalogErrors = validateControlCatalog()
  if (catalogErrors.length) {
    throw new Error(`Control catalog invalid: ${catalogErrors.join('; ')}`)
  }
  const terrainReader = createTerrainDaylightReader()
  const sharedStateReader = sharedStateEnabled ? createSharedStateReader() : null
  const ownerPlugins = householdMiddlewarePlugins({ releaseMode, upstream: OPENHAB, authorization: proxyAuthorization, profilePath: process.env.EARTHSHIP_SHADE_OWNER_PROFILE, sharedStateEnabled, sharedStateReader, terrainReader })
  const presentationSources = new Map(ownerPlugins.flatMap(plugin => [...(plugin.presentationSources ?? [])]))
  return {
    cacheDir: mode === 'test' ? '.superpowers/test-cache/vitest' : undefined,
    plugins: [sharedStateEnabled && {
      name: 'shared-header-advice',
      apply: 'build',
      enforce: 'pre',
      resolveId(id, importer) {
        // The header passes only the header prop. Resolve its selected component
        // before Svelte imports the compatibility transport and ticket handling.
        if (id === './DecisionRecommendations.svelte' &&
            importer === fileURLToPath(new URL('./src/lib/ui/Header.svelte', import.meta.url))) {
          return fileURLToPath(new URL('./src/lib/ui/HouseholdAdvice.svelte', import.meta.url))
        }
      },
    }, chartRenderingTransportPlugin(), svelteEventLifecyclePlugin(), ...ownerPlugins, householdPresentationPlugin({ upstream: OPENHAB, authorization: proxyAuthorization, presentationSources, releaseMode, sharedStateEnabled, sharedStateReader, terrainReader }), svelte(), buildIdentityPlugin(releaseMode, sharedStateEnabled)],
    define: {
      'import.meta.env.VITE_HOUSEHOLD_SHARED_STATE': JSON.stringify(sharedStateEnabled ? 'true' : 'false'),
      __EARTHSHIP_RELEASE_MODE__: JSON.stringify(releaseMode),
    },
    test: {
      include: ['tests/**/*.{test,spec}.{js,mjs,cjs,ts,mts,cts,jsx,tsx}'],
      // Root .test.mjs files use node:test and run through npm run test:node.
      exclude: [...configDefaults.exclude, 'tests/*.test.mjs', 'tests/e2e/**', '**/.worktrees/**', '**/artifacts/**'],
      // The console renders local-calendar semantics (season countdown, local
      // day history ranges, wall-clock rule tests), so assertions are written
      // against the household timezone. Pin it: CI runners are UTC, and the
      // 2026 autumn equinox lands 00:13 UTC on Sep 23 but 18:13 local on Sep
      // 22 — an unpinned run flips the day count and reds the suite.
      env: { TZ: HOUSEHOLD_TZ },
    },
    server: {
      // Development builds and private diagnostics must not reload household screens.
      watch: { ignored: ['**/.worktrees/**', '**/.superpowers/**'] },
      fs: { deny: [...HOUSEHOLD_FS_DENY, '**/deploy/lorawan/private/**', '**/*.sqlite', '**/*.sqlite-*'] },
      // Vite's DNS-rebinding protection only admits localhost + literal IPs
      // by default; household clients (tablet, Shield) reach the console by
      // hostname, so allow this machine's real names explicitly. Keep this a
      // literal list — never `true` — so arbitrary rebound names stay blocked.
      allowedHosts: ['ogsatoth', 'ogsatoth.local', 'ogsatoth.lan'],
      proxy: {
        '/rest': {
          target: OPENHAB,
          changeOrigin: true,
          configure(proxy) {
            proxy.on('proxyReq', (proxyReq) => {
              if (!proxyAuthorization) return
              proxyReq.setHeader('Authorization', proxyAuthorization)
            })
          },
        },
      },
    },
  }
})
