import test from 'node:test'
import assert from 'node:assert/strict'
import { inspectBrowserModules } from '../scripts/browser-presentation-boundary.mjs'

test('shared builds reject inactive legacy advice chunks while compatibility builds retain them', () => {
  const legacy = ['src/lib/ui/LegacyDecisionRecommendations.svelte', 'src/lib/household/legacyAdviceTransport.js']
  const ids = [...legacy, 'src/lib/ui/HouseholdAdvice.svelte'].map(path => '/repo/' + path + '?compiled')
  assert.deepEqual(inspectBrowserModules(ids, '/repo', { sharedStateEnabled: true }).forbidden, legacy.sort())
  assert.deepEqual(inspectBrowserModules(ids, '/repo', { sharedStateEnabled: false }).forbidden, [])
})

test('only the two solar views are included in the rendering client', () => {
  const views = ['SolarDetail', 'SolarOutlook'].map(name => 'src/lib/ui/' + name + '.svelte')
  const computations = ['src/server/presentation/solarOutlook.js', 'src/server/presentation/decisionComparison.js',
    'src/server/presentation/dayReview.js', 'src/lib/household/stateViews.js', 'src/lib/energy/selectedDailyPv.js']
  const ids = [...views, ...computations].map(path => '/repo/' + path + '?compiled')
  const report = inspectBrowserModules(ids, '/repo', { sharedStateEnabled: true })
  assert.deepEqual(report.forbidden, computations.sort())
  assert.deepEqual(report.local.filter(item => item.role === 'rendering').map(item => item.path), views)
})
