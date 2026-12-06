import {installPreparedStream} from './prepared-stream-fixture.js';
import {prepareLegacyAdvice} from '../../src/server/presentation/legacyAdvice.js';
import {expect,test} from './fixture-test.js';import {createServer} from './fixture-server.js';import fixture from '../fixtures/household-advice-v1.json' with {type:'json'};
let server,baseURL;
test.beforeAll(async()=>{server=await createServer({root:process.cwd(),logLevel:'error',server:{port:0,strictPort:false}});await server.listen();baseURL=server.resolvedUrls.local[0];});
test.afterAll(async()=>{await server?.close();});
async function prepareAdviceFixture(page, report) {
  let serverNow = Date.parse(report.evaluated_at);
  const requests = [];
  const ticketId = '11111111-1111-4111-8111-111111111111';
  const interaction = (phase, notice = '') => ({
    schema: 'earthship-advice-interaction/v1', ticketId, phase, notice,
  });
  await page.clock.install({time: new Date(serverNow)});
  await installPreparedStream(page, {});
  await page.route('**/api/household-advice-presentation', route => route.fulfill({json: {
    schema: 'earthship-legacy-advice-view/v1', ...prepareLegacyAdvice({raw: JSON.stringify(report)}, {nowMs: serverNow}),
    leaseMs: 5000, refreshAfterMs: 3000,
  }}));
  await page.route('**/api/household-advice-interactions/prepare', route => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({json: interaction('prepared')});
  });
  await page.route('**/api/household-advice-interactions/submit', route => {
    expect(route.request().postDataJSON()).toEqual({ticketId});
    return route.fulfill({json: interaction('confirmed', 'Acknowledgment recorded')});
  });
  return {
    requests,
    async expire() {
      serverNow += 121000;
      await page.clock.fastForward(121000);
    },
  };
}
for(const size of [{width:1340,height:800},{width:1280,height:720}])test(`decision cards are readable, bounded and non-actuating at ${size.width}`,async({page})=>{
 await page.setViewportSize(size);
 const advice=await prepareAdviceFixture(page,fixture);
 await page.goto(baseURL,{waitUntil:'domcontentloaded'});const summary=page.getByRole('button',{name:/Open living shades to 100% open/});await expect(summary).toBeVisible();
 const clock=await page.locator('header.header .clock').boundingBox(),entry=await summary.boundingBox();expect(Math.abs((entry.y+entry.height/2)-(clock.y+clock.height/2))).toBeLessThan(14);expect(await page.locator('header.header').evaluate(e=>e.getBoundingClientRect().height)).toBe(44);expect(await page.locator('main.screen .decisions').count()).toBe(0);await summary.click();const region=page.getByRole('region',{name:'Household decision support'});
 await expect(region.locator('.action').filter({hasText:'Open living shades to 100% open'})).toBeVisible();await expect(region.getByText('Manual advice')).toBeVisible();
 const box=await region.boundingBox();expect(box.width).toBeGreaterThan(500);expect(box.x+box.width).toBeLessThanOrEqual(size.width);
 await region.getByText('Baseline, alternatives and uncertainty').click();
 await expect(region.getByText('Baseline:',{exact:false})).toBeVisible();
 await region.getByRole('button',{name:'Seen'}).click();await expect(region.getByText('Acknowledgment recorded')).toBeVisible();
 expect(advice.requests).toEqual([expect.objectContaining({kind:'acknowledge',contract:expect.any(String)})]);
 await page.screenshot({path:`/tmp/earthship-decision-${size.width}.png`});
 await advice.expire();await expect(region.getByText(/Last advice expired/)).toBeVisible();await expect(region.getByRole('button',{name:'Seen'})).toHaveCount(0);await expect(page.locator('button.header-summary')).toHaveText('Awaiting fresh evidence');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});
for(const size of [{width:1340,height:800},{width:1280,height:720}])test(`provisional suggestions share the clock row and preserve alert space at ${size.width}`,async({page})=>{
 const {default:provisional}=await import('../fixtures/household-provisional-advice-v1.json',{with:{type:'json'}});
 await page.setViewportSize(size);
 const advice=await prepareAdviceFixture(page,provisional);
 await page.goto(baseURL+'#/home',{waitUntil:'domcontentloaded'});const summary=page.getByRole('button',{name:/^Ventilate briefly/});await expect(summary).toBeVisible();
 const clock=await page.locator('header.header .clock').boundingBox(),box=await summary.boundingBox();expect(box.y).toBeGreaterThanOrEqual(0);expect(box.y+box.height).toBeLessThanOrEqual(44);expect(Math.abs(box.y+box.height/2-clock.y-clock.height/2)).toBeLessThan(14);
 expect(await page.locator('main.screen .decisions').count()).toBe(0);await summary.click();const region=page.getByRole('region',{name:'Household decision support'});
 await expect(region.getByText(/80°F indoors and 60°F outdoors/)).toBeVisible();await expect(region.getByText(/70–76°F/).first()).toBeVisible();expect(await region.getByText(/unconfirmed|shade state|window state/i).count()).toBe(0);
 await page.getByRole('button',{name:'Close suggestions',exact:true}).click();await expect(region).not.toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth)).toBe(true);
 await page.screenshot({path:`/tmp/earthship-provisional-header-${size.width}.png`});
 await advice.expire();await expect(page.locator('button.header-summary')).toHaveText('Awaiting fresh evidence');
});
