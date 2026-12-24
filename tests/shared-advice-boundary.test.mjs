import test from 'node:test'
import assert from 'node:assert/strict'
import { inspectBrowserModules } from '../scripts/browser-presentation-boundary.mjs'

test('shared builds reject inactive legacy advice chunks while compatibility builds retain them', () => {
  const legacy = ['src/lib/ui/LegacyDecisionRecommendations.svelte', 'src/lib/household/legacyAdviceTransport.js']
  const ids = [...legacy, 'src/lib/ui/HouseholdAdvice.svelte'].map(path => '/repo/' + path + '?compiled')
  assert.deepEqual(inspectBrowserModules(ids, '/repo', { sharedStateEnabled: true }).forbidden, legacy.sort())
  assert.deepEqual(inspectBrowserModules(ids, '/repo', { sharedStateEnabled: false }).forbidden, [])
})
