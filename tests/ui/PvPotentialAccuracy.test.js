// @vitest-environment jsdom
import { cleanup,render,waitFor } from '@testing-library/svelte';
import { afterEach,expect,it,vi } from 'vitest';
vi.mock('svelte',async()=>import('../../node_modules/svelte/src/index-client.js'));
import PvPotentialAccuracy from '../../src/lib/ui/PvPotentialAccuracy.svelte';
import { pvPerformance,PV_REPORT_NOW } from '../fixtures/daily-pv-performance.js';
import { presentationScope } from '../../src/lib/presentation/state.js';
import { prepareProfiledEnergy } from '../../src/server/presentation/profiledEnergy.js';

vi.mock('../../src/lib/presentation/state.js', async () => {
  const { writable } = await import('svelte/store');
  const scope = writable({ snapshot: null });
  return { presentationScope: () => scope };
});
const scope = presentationScope('profiled-energy');
afterEach(() => { cleanup(); scope.set({ snapshot: null }); });

function serve(report, nowMs = PV_REPORT_NOW) {
  scope.set({ snapshot: prepareProfiledEnergy({ pv: JSON.stringify(report) }, { nowMs }) });
}
it.each([true,false])('shows eligible PV errors separately from censored evidence (collecting=%s)',async collecting=>{
 serve(pvPerformance({ collecting }));
 const {container}=render(PvPotentialAccuracy);
 await waitFor(()=>expect(container.querySelector('table[aria-label="PV potential forecast accuracy"]')).not.toBeNull());
 expect(container.textContent).toContain('charging/clipping');expect(container.textContent).toContain('166 hours without a recorded score');
 if(collecting){expect(container.textContent).toContain('Collecting eligible daylight observations');expect(container.textContent).not.toContain('0.0 W');}
 else{expect(container.textContent).toContain('200.0');expect(container.textContent).toContain('125.0');expect(container.textContent).toContain('12 / 12');}
 expect(container.querySelectorAll('button,form')).toHaveLength(0);
});
it('withholds invalid reports and labels valid stale reports',async()=>{
 serve({ malformed: true });
 const view = render(PvPotentialAccuracy);
 expect(view.container.textContent).toContain('collecting or unavailable');
 expect(view.container.querySelector('table')).toBeNull();
 serve(pvPerformance(), PV_REPORT_NOW + 3 * 3_600_000);
 await waitFor(() => expect(view.container.textContent).toContain('PV accuracy report is stale'));
});
it('shows component power accuracy with its method and honest daily-total scope',async()=>{
 const {componentPvPerformance}=await import('../fixtures/daily-pv-performance.js');
 serve(componentPvPerformance());
 const {container}=render(PvPotentialAccuracy);
 await waitFor(()=>expect(container.querySelector('table')).not.toBeNull());
 expect(container.textContent).toContain('Constituent power intervals of published daily totals');
 expect(container.textContent).toContain('Native components');
 expect(container.textContent).not.toContain('independent');
});
