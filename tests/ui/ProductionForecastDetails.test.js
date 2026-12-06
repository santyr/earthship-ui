// @vitest-environment jsdom
import {cleanup,render,screen,fireEvent} from '@testing-library/svelte';
import {afterEach,it,expect,vi} from 'vitest';
vi.mock('svelte',async()=>import('../../node_modules/svelte/src/index-client.js'));
import original from '../fixtures/weather-production.json';
import ProductionForecastDetails from '../../src/lib/ui/ProductionForecastDetails.svelte';
import { parseProductionWeather } from '../../src/lib/weather/productionForecast.js';
import { prepareProductionForecastDetails } from '../../src/server/presentation/productionForecastDetails.js';

afterEach(cleanup);

function renderDetails(issueSha256 = original.issue_sha256) {
  const nowMs = Date.parse(original.published_at) + 1000;
  const product = parseProductionWeather(JSON.stringify(original), { issueSha256, nowMs });
  const hourEnds = [...new Set(original.rows.map(row => row.target_end))];
  const hours = hourEnds.slice(0, 12).map(at => ({ at }));
  return render(ProductionForecastDetails, { presentation: prepareProductionForecastDetails({ product, hours }) });
}

it('shows active original means, local ranges, native quantities and finite training support',()=>{
 renderDetails();
 expect(screen.getByText('Active production forecast · experimental')).toBeTruthy();
 expect(screen.getByText(/Local temperature mean/)).toBeTruthy();
 expect(screen.getByText(/Local p10–p90/)).toBeTruthy();
 expect(screen.getByText(/Hourly wind estimate unavailable/)).toBeTruthy();
 expect(screen.getByText(/local target dates/)).toBeTruthy();
 expect(screen.getByText(/Local interval coverage is unverified/)).toBeTruthy();
});
it('withholds a valid optional report from a different core issue',()=>{
 renderDetails('f'.repeat(64));
 expect(screen.getByRole('status').textContent).toContain('Production ranges unavailable');
 expect(screen.queryByText(/Local temperature mean/)).toBeNull();
});
it('changes to a real published hour and names the hourly wind approximation',async()=>{
 renderDetails();
 const row=original.rows.find(r=>r.kind==='wind');
 await fireEvent.change(screen.getByRole('combobox',{name:'Production forecast hour'}),{target:{value:row.target_end}});
 expect(screen.getByText(/Local station hourly wind mean/)).toBeTruthy();
 expect(screen.getByText(/Native boundary-mean hourly approximation/)).toBeTruthy();
});
