// @vitest-environment jsdom
import { cleanup,render,waitFor } from '@testing-library/svelte';
import { afterEach,expect,it,vi } from 'vitest';
vi.mock('svelte',async()=>import('../../node_modules/svelte/src/index-client.js'));
import PvPotentialAccuracy from '../../src/lib/ui/PvPotentialAccuracy.svelte';
import { pvPerformance,PV_REPORT_NOW } from '../fixtures/daily-pv-performance.js';
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals();});
it.each([true,false])('shows eligible PV errors separately from censored evidence (collecting=%s)',async collecting=>{
 vi.spyOn(Date,'now').mockReturnValue(PV_REPORT_NOW);vi.stubGlobal('fetch',async()=>new Response(JSON.stringify(pvPerformance({collecting}))));
 const {container}=render(PvPotentialAccuracy);
 await waitFor(()=>expect(container.querySelector('table[aria-label="PV potential forecast accuracy"]')).not.toBeNull());
 expect(container.textContent).toContain('charging/clipping');expect(container.textContent).toContain('166 hours without a recorded score');
 if(collecting){expect(container.textContent).toContain('Collecting eligible daylight observations');expect(container.textContent).not.toContain('0.0 W');}
 else{expect(container.textContent).toContain('200.0');expect(container.textContent).toContain('125.0');expect(container.textContent).toContain('12 / 12');}
 expect(container.querySelectorAll('button,form')).toHaveLength(0);
});
it('withholds invalid reports and labels valid stale reports',async()=>{
 vi.spyOn(Date,'now').mockReturnValue(PV_REPORT_NOW+3*3600000);vi.stubGlobal('fetch',async()=>new Response(JSON.stringify(pvPerformance())));
 const {container}=render(PvPotentialAccuracy);await waitFor(()=>expect(container.textContent).toContain('PV accuracy report is stale'));
});
it('shows component power accuracy with its method and honest daily-total scope',async()=>{
 const {componentPvPerformance}=await import('../fixtures/daily-pv-performance.js');
 vi.spyOn(Date,'now').mockReturnValue(PV_REPORT_NOW);vi.stubGlobal('fetch',async()=>new Response(JSON.stringify(componentPvPerformance())));
 const {container}=render(PvPotentialAccuracy);
 await waitFor(()=>expect(container.querySelector('table')).not.toBeNull());
 expect(container.textContent).toContain('Constituent power intervals of published daily totals');
 expect(container.textContent).toContain('Native components');
 expect(container.textContent).not.toContain('independent');
});

it('shows selected forecast error with unavailable raw comparison and no controls',async()=>{
  const {componentPvPerformance}=await import('../fixtures/daily-pv-performance.js');
  const v=componentPvPerformance();v.schema='earthship-pv-potential-performance/v3';
  Object.assign(v.cohorts[0],{metric_population:'selected_array_dc_original_five_minute_power',
    calibration_policy_sha256:null,solar_grid_sha256:null,baseline_rule:null,baseline_mae_w:null,adjusted_bins:0});
  vi.spyOn(Date,'now').mockReturnValue(PV_REPORT_NOW);vi.stubGlobal('fetch',async()=>new Response(JSON.stringify(v)));
  const {container,getByText}=render(PvPotentialAccuracy);
  await waitFor(()=>expect(getByText('Selected shared intervals')).toBeTruthy());
  const cells=container.querySelector('tbody tr').querySelectorAll('td');
  expect(cells[1].textContent).toBe('—');expect(cells[2].textContent).toBe('125.0');
  expect(cells[0].title).not.toContain('legacy');
  expect(container.textContent).toContain('raw-model comparison is unavailable');
  expect(container.textContent).not.toContain('Policy legacy');
  expect(container.querySelector('button,input,form,select')).toBeNull();
});
