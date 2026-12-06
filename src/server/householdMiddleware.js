import { skylightsPlugin } from './skylights.js'
import { shadeScreenPlugin } from './shades/screenPlugin.js'
import { openhabProxyGuard } from './openhabProxyGuard.js'
import { shadePreviewPlugin, createShadePreviewState } from '../lib/shades/previewServer.js'
import { shadePolicyPlugin } from '../lib/shades/policyServer.js'
import { shadeExecutionPlugin } from '../lib/shades/executionServer.js'
import { householdObservationPlugin } from '../lib/household/observationServer.js'
import { householdAdvicePlugin } from '../lib/household/adviceServer.js'
import { terrainDaylightPlugin } from '../lib/weather/terrainDaylightServer.js'

// Shared registration order for the household HTTP runtime. These factories
// retain the existing endpoint owners and lifecycle hooks. A production host
// must invoke configResolved before configureServer and close hooks on shutdown.
// REST forwarding and static asset delivery are host responsibilities.
export function householdMiddlewarePlugins({ releaseMode, upstream, authorization, profilePath, terrainReader, householdStatePath, sharedStateReader, sharedStateEnabled = process.env.VITE_HOUSEHOLD_SHARED_STATE === 'true' }) {
  let runtime
  const execution = shadeExecutionPlugin({ profilePath, upstream, authorization, onRuntime: value => { runtime = value } })
  const installation = () => runtime.installation()
  const preview = createShadePreviewState({ installation })
  return [
    skylightsPlugin({ upstream, authorization, releaseMode }),
    openhabProxyGuard(releaseMode, upstream, authorization),
    shadePreviewPlugin({ state: preview }),
    shadePolicyPlugin({ upstream, authorization }),
    execution,
    shadeScreenPlugin({ installation, preview, owner: runtime.owner, upstream, authorization }),
    householdObservationPlugin({ sharedStateEnabled, householdStatePath, sharedStateReader }),
    householdAdvicePlugin(),
    terrainDaylightPlugin({ ...(terrainReader ? {reader: terrainReader} : {}) }),
  ]
}
