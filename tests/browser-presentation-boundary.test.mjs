import {test} from 'node:test';
import assert from 'node:assert/strict';
import {inspectBrowserModules} from '../scripts/browser-presentation-boundary.mjs';
test('compiler boundary admits rendering, geometry and transport while refusing domain modules and unclassified code',()=>{
 const root='/fixture/app';
 const result=inspectBrowserModules(['src/lib/charts/preparedHistory.js',root+'/src/lib/presentation/state.js',root+'/src/screens/Home.svelte',root+'/index.html',root+'/src/lib/ui/homeCardState.js',root+'/src/lib/openhab/store.js',root+'/src/server/presentation/homeLive.js',root+'/src/lib/newCalculation.js',root+'/node_modules/suncalc/suncalc.js','/@vite/client'],root);
 assert.deepEqual(result.forbidden,['/@vite/client',root+'/node_modules/suncalc/suncalc.js','src/lib/newCalculation.js','src/lib/openhab/store.js','src/lib/ui/homeCardState.js','src/server/presentation/homeLive.js']);
 assert.equal(result.local.find(row=>row.path==='src/lib/charts/preparedHistory.js').role,'rendering');
 assert.equal(result.local.find(row=>row.path==='src/lib/presentation/state.js').role,'transport');
});

test('legacy OpenHAB acquisition and domain calculations stay outside the production browser graph', () => {
  const legacyModules = [
    'src/lib/alerts/alertStore.js',
    'src/lib/household/recommendationState.js',
    'src/lib/openhab/sse.js',
    'src/lib/openhab/store.js',
    'src/lib/sensors/view.js',
    'src/lib/ui/BtcTicker.svelte',
    'src/lib/weather/forecastDetail.js',
    'src/lib/weather/stationPresentation.js',
    'src/screens/Ventilation.svelte',
  ];
  const root = '/fixture/app';
  const compilerIds = legacyModules.map(path => path.endsWith('.svelte')
    ? `${root}/${path}?svelte&type=script`
    : `${root}/${path}`);
  assert.deepEqual(inspectBrowserModules(compilerIds, root).forbidden, legacyModules);
});
