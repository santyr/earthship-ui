import { expect, test } from './fixture-test.js';
import { installPreparedStream } from './prepared-stream-fixture.js';
import { COMPARISON_ITEMS, prepareForecastComparison } from '../../src/server/presentation/forecastComparison.js';
import { prepareForecastWithDetails } from '../../src/server/presentation/forecastDetails.js';
import { readFileSync } from 'node:fs';

const fixture=JSON.parse(readFileSync(new URL('../fixtures/weathernext-shadow-v2.json',import.meta.url),'utf8'));
const targets=[{name:'tablet',width:1340,height:800},{name:'laptop',width:1280,height:720}];
let server,baseURL;
test.beforeAll(async()=>{
  const {createServer}=await import('./fixture-server.js');
  server=await createServer({root:process.cwd(),logLevel:'error',server:{host:'127.0.0.1',port:0,strictPort:false}});
  await server.listen();baseURL=server.resolvedUrls.local[0];
});
test.afterAll(async()=>{await server?.close();});
for(const target of targets){
  test(`comparison stays inside the forecast tile and is clickable on ${target.name}`,async({page})=>{
    await page.setViewportSize({width:target.width,height:target.height});
    const nowMs = Date.parse('2026-01-01T00:31:00Z');
    const raws = Object.fromEntries(COMPARISON_ITEMS.map(name => [name, JSON.stringify(fixture)]));
    const comparison = prepareForecastComparison(raws, {nowMs});
    const forecast = prepareForecastWithDetails({core:{acquiredAt:nowMs}}, {nowMs,sharedStateEnabled:false});
    await installPreparedStream(page, {'forecast-daily':forecast.data,'forecast-comparison':comparison.data});
    await page.goto(baseURL+'#/weather',{waitUntil:'domcontentloaded'});
    const button=page.getByRole('button',{name:'Local correction · shadow',exact:true});
    await expect(button).toBeVisible();
    const entry=await button.boundingBox(),tile=await page.locator('.daily-cell').boundingBox();
    expect(entry.y).toBeGreaterThanOrEqual(tile.y);
    expect(entry.x).toBeGreaterThanOrEqual(tile.x);
    expect(entry.x+entry.width).toBeLessThanOrEqual(tile.x+tile.width+1);
    await button.click({timeout:5000});
    const dialog=page.getByRole('dialog',{name:'WeatherNext local correction'});
    await expect(dialog.getByRole('columnheader',{name:'Raw WeatherNext',exact:true})).toBeVisible();
    const bounds=await dialog.boundingBox();
    expect(bounds.x).toBeGreaterThanOrEqual(0);expect(bounds.y).toBeGreaterThanOrEqual(0);
    expect(bounds.x+bounds.width).toBeLessThanOrEqual(target.width+1);
    expect(bounds.y+bounds.height).toBeLessThanOrEqual(target.height+1);
    await dialog.getByRole('button',{name:'Close forecast details'}).click();
    await expect(dialog).toHaveCount(0);await expect(button).toBeFocused();
  });
}
