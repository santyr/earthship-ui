// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest';
import { render, cleanup } from '@testing-library/svelte';
import { fixture, now } from '../fixtures/daily-pv-potential.js';
import { parseDailyPvPotential } from '../../src/lib/energy/dailyPvPotential.js';
import { prepareDailyForecastDays } from '../../src/server/presentation/dailyForecast.js';
vi.mock('svelte',async()=>import('../../node_modules/svelte/src/index-client.js'));
import DailyForecast from '../../src/lib/ui/DailyForecast.svelte';
const days=[{date:'2026-10-19',label:'Today',summary:{highF:65,lowF:46,precipPct:null,precipSumIn:0,pvKwh:null,weatherCode:null,cloudPct:40}}];
afterEach(cleanup);

function renderForecast(report, { variant = 'home', nowMs = now } = {}) {
  const dailyPv = parseDailyPvPotential(JSON.stringify(report), { nowMs });
  return render(DailyForecast, { days: prepareDailyForecastDays(days, { dailyPv }), variant });
}

it.each(['home','weather'])('renders separate daily PV potential on %s cards',variant=>{
 const {container}=renderForecast(fixture(), { variant });
 const pv=container.querySelector('[data-testid="daily-pv-potential"]');expect(pv).not.toBeNull();
 expect(pv.textContent).toContain('PV 1.3 kWh');expect(pv.title).toContain('before battery acceptance');
 expect(container.textContent).not.toContain('remaining');
});
it('withdraws expired potential rather than reusing an old daily estimate',()=>{
 const {container}=renderForecast(fixture(), { nowMs: now + 90 * 60_000 });expect(container.querySelector('[data-testid="daily-pv-potential"]')).toBeNull();
});

it('labels provisional empirical calibration without claiming captured PV',async()=>{
 const {calibratedFixture}=await import('../fixtures/daily-pv-potential.js');
 const {container}=renderForecast(calibratedFixture());const pv=container.querySelector('[data-testid="daily-pv-potential"]');
 expect(pv?.title).toContain('empirically adjusted over the next 24 hours');expect(pv?.title).toContain('before battery acceptance');
});

it('labels the supported long-horizon policy without a misleading 24-hour limit',async()=>{
 const {calibratedFixture}=await import('../fixtures/daily-pv-potential.js');const v=calibratedFixture();
 v.schema='earthship-daily-pv-potential/v3';v.confidence='provisional_empirical_supported_horizon';v.calibration.policySha256='f'.repeat(64);
 v.calibration.applyThroughAt=new Date(now+336*3600000).toISOString();v.days[0].calibrationScope='empirical_supported_horizon';
 const {container}=renderForecast(v);const pv=container.querySelector('[data-testid="daily-pv-potential"]');
 expect(pv?.title).toContain('empirically adjusted in supported solar positions');expect(pv?.title).not.toContain('next 24 hours');
});

it('labels active native-component correction and preserves raw fallback identity',async()=>{
 const {componentFixture}=await import('../fixtures/daily-pv-potential.js');const v=componentFixture();
 const {container}=renderForecast(v);const pv=container.querySelector('[data-testid="daily-pv-potential"]');
 expect(pv.title).toContain('Experimental native solar components');
 expect(pv.title).toContain('native segments only');expect(pv.title).not.toContain('next 24 hours');
});
