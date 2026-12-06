import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { realpathSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

export const SVELTE_EVENTS_SHA256 = 'b0ce4fb1425a80efdae0e2142bed5e0c7e94cd059e6f15a5572f2bad0314072d'
export const SVELTE_PACKAGE_SHA256 = '74cdc2451096e25b40d318a8fda860f901b068f30b118017a875acc5e023786f'
const sha = value => createHash('sha256').update(value).digest('hex')
export function releaseDelegatedEventAfterTask(source) {
  if (sha(source) !== SVELTE_EVENTS_SHA256) throw Error('Review changed Svelte event runtime before applying lifecycle adaptation')
  // Keep Firefox's expando/GC protection through all listeners and microtasks.
  // A single next-task callback then releases the last event and detached DOM.
  return source.replace('let last_propagated_event = null;', 'let last_propagated_event = null;\nlet earthship_event_release_pending = false;')
    .replace('last_propagated_event = event;', `last_propagated_event = event;
  if (!earthship_event_release_pending) {
    earthship_event_release_pending = true;
    setTimeout(() => {
      last_propagated_event = null;
      earthship_event_release_pending = false;
    }, 0);
  }`)
}

export function svelteEventLifecyclePlugin() {
  const require = createRequire(import.meta.url)
  const metadataPath = require.resolve('svelte/package.json'), metadataRaw = readFileSync(metadataPath)
  if (sha(metadataRaw) !== SVELTE_PACKAGE_SHA256) throw Error('Review changed Svelte package metadata before applying lifecycle adaptation')
  const metadata = JSON.parse(metadataRaw)
  const target = realpathSync(resolve(dirname(metadataPath), 'src/internal/client/dom/elements/events.js'))
  const adapterSha256 = sha(readFileSync(fileURLToPath(import.meta.url)))
  let applied = false
  return { name: 'earthship-svelte-event-lifecycle', apply: 'build', enforce: 'pre',
    transform(source, id) {
      const path = id.split('?')[0]
      if (!path.endsWith('/internal/client/dom/elements/events.js')) return null
      if (realpathSync(path) !== target) throw Error('Unexpected second Svelte event runtime')
      applied = true
      return { code: releaseDelegatedEventAfterTask(source), map: null }
    },
    generateBundle() {
      this.emitFile({ type: 'asset', fileName: 'framework-lifecycle.json', source: JSON.stringify({
        schema: 'earthship-framework-event-lifecycle/v1', package: metadata.name, version: metadata.version,
        originalPackageMetadataSha256: SVELTE_PACKAGE_SHA256,
        originalSourceSha256: SVELTE_EVENTS_SHA256, adapterSha256, applied,
        maximumPendingReleaseTasks: 1, originalInstalledPackageChanged: false,
      }) })
    },
  }
}
