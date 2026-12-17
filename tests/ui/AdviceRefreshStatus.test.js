// @vitest-environment jsdom
import {render,cleanup,waitFor} from '@testing-library/svelte';
import {afterEach,expect,it,vi} from 'vitest';
vi.mock('svelte',async()=>import('../../node_modules/svelte/src/index-client.js'));
vi.mock('../../src/lib/household/legacyAdviceTransport.js', async () => {
  const { writable } = await import('svelte/store');
  return { legacyAdvicePresentation: writable({ snapshot: null }) };
});
import DecisionRecommendations from '../../src/lib/ui/LegacyDecisionRecommendations.svelte';
import { legacyAdvicePresentation } from '../../src/lib/household/legacyAdviceTransport.js';
import { prepareLegacyAdvice } from '../../src/server/presentation/legacyAdvice.js';
import fixture from '../fixtures/household-advice-v1.json';
import provisional from '../fixtures/household-provisional-advice-v1.json';
afterEach(cleanup);
function setup(report=fixture,delta=0,status='current'){
 const nowMs = Date.parse(report.evaluated_at) + delta;
 const snapshot = prepareLegacyAdvice({ raw: JSON.stringify(report), refreshFailed: status === 'failed' }, { nowMs });
 legacyAdvicePresentation.set({ snapshot });
}
it('shows only current action text and suppresses expired actions on a prepared refresh',async()=>{
 setup();const r=render(DecisionRecommendations,{header:true});
 expect(r.container.querySelector('.header-summary').textContent).toBe('Open living shades to 100% open');
 expect(r.container.querySelector('.header-summary').getAttribute('aria-label')).toBe('Open living shades to 100% open');
 setup(fixture, 180_000);
 await waitFor(()=>expect(r.container.querySelector('.header-summary').textContent).toBe('Awaiting fresh evidence'));
 expect(r.container.querySelector('.header-summary').textContent).not.toContain('Open living shades');
 expect(r.container.textContent).toContain('Last advice expired');expect(r.container.querySelector('.cards .action')).toBeNull();
});
it('retains failed-read evidence and its issue time while suppressing controls',()=>{
 setup(fixture,60000,'failed');const r=render(DecisionRecommendations,{header:true});
 expect(r.container.querySelector('.header-summary').textContent).toBe('Awaiting fresh evidence');
 expect(r.container.textContent).toContain('Update failed');expect(r.container.textContent).toContain('updates every 5 minutes');
 expect(r.container.querySelector('.cards .action')).toBeNull();
});
it('marks a provisional comparison stale at its own earlier source horizon',()=>{
 const report=structuredClone(provisional);const at=Date.parse(report.evaluated_at);report.valid_until=new Date(at+300000).toISOString();
 for(const d of Object.values(report.domains))if(d.reason.startsWith('provisional_')){d.valid_until=new Date(at+15000).toISOString();d.comparison.forEach(c=>c.horizon_end=d.valid_until);}
 setup(report,60000);const r=render(DecisionRecommendations,{header:true});
 expect(r.container.querySelector('.header-summary').textContent).toBe('Awaiting fresh evidence');
 expect(r.container.querySelector('.header-summary').textContent).not.toContain('Ventilate');
 expect(r.container.textContent).toContain('expired');
});
