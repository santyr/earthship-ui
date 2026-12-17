import {test,expect} from './fixture-test.js';
import {createServer} from './fixture-server.js';
import {installPreparedStream,publishPreparedScope} from './prepared-stream-fixture.js';
import {prepareForecastWithDetails} from '../../src/server/presentation/forecastDetails.js';
import {readFileSync} from 'node:fs';
const rainOriginal=JSON.parse(readFileSync(new URL('../fixtures/weather-rain-shadow.json',import.meta.url),'utf8'));
const marginalOriginal=JSON.parse(readFileSync(new URL('../fixtures/weather-marginal-shadow.json',import.meta.url),'utf8'));
test.use({hasTouch:true});
const NOW=Date.parse(rainOriginal.generated_at)+1000;let server,baseURL;
test.beforeAll(async()=>{server=await createServer({root:process.cwd(),logLevel:'error',server:{port:0,strictPort:false}});await server.listen();baseURL=server.resolvedUrls.local[0];});test.afterAll(async()=>{await server?.close();});
function move(value,delta){if(typeof value==='string'&&/^\d{4}-\d\d-\d\dT/.test(value)&&Number.isFinite(Date.parse(value)))return new Date(Date.parse(value)+delta).toISOString();if(Array.isArray(value))return value.map(v=>move(v,delta));if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).map(([k,v])=>[k,move(v,delta)]));return value;}
async function open(page,width,height,mode='ready'){
 await page.setViewportSize({width,height});await page.clock.install({time:new Date(NOW)});
 const detail={version:1,generatedAt:new Date(NOW).toISOString(),timezone:'America/Denver',days:[{date:'2026-10-22',label:'Today',summary:{highF:72,lowF:70,precipPct:0,weatherCode:1,pvKwh:1},hours:[21,22,23].map(h=>({at:`2026-10-22T${h}:00:00Z`,tempF:70,precipPct:0,radiationWm2:100,windMph:0,weatherCode:1}))}]};
 const rain=structuredClone(rainOriginal),marginal=move(marginalOriginal,Date.parse(rain.generated_at)-Date.parse(marginalOriginal.generated_at));if(mode==='stale')rain.valid_until=rain.generated_at;if(mode==='malformed')rain.schema='unknown';
 if(mode==='zero-null'){for(const head of Object.keys(rain.rows[0].raw_means_mm))rain.rows[0].raw_means_mm[head]=0;rain.rows[0].raw_means_mm.imerg_tp_1hr=null;}
 const prepare=online=>prepareForecastWithDetails({core:{detailRaw:JSON.stringify(detail),acquiredAt:NOW},
  supplements:{rain:online?JSON.stringify(rain):null,marginal:JSON.stringify(marginal)}},{sharedStateEnabled:false,nowMs:NOW});
 const forecast=prepare(mode!=='offline');
 const scope='forecast-verification-0';
 await installPreparedStream(page,{...forecast.scopes,'forecast-daily':forecast.data,'forecast-hourly':forecast.hourlyData,
  ...(mode==='loading'?{[scope]:null}:{})});
 const rawRequests=[];page.on('request',r=>{const path=new URL(r.url()).pathname;if(path.startsWith('/api/weather-'))rawRequests.push(path);});
 const activeVerification=()=>page.evaluate(()=>window.fixturePresentationScopes().filter(scope=>scope.startsWith('forecast-verification-')));
 const setOnline=online=>publishPreparedScope(page,scope,prepare(online).scopes[scope]);
 await page.goto(baseURL+'#/weather');
 await page.locator('[data-forecast-day]').first().click();
 const dialog=page.getByRole('dialog',{name:/Today forecast/i});
 await expect(dialog).toBeVisible();
 await expect(dialog.locator('.hour-temp').first()).toHaveText('70°');
 // The first three instants arrive as UTC. The next nine are local gaps.
 await expect(dialog.locator('.hour-time')).toHaveText([
  '3 PM', '4 PM', '5 PM', '6 PM', '7 PM', '8 PM', '9 PM', '10 PM', '11 PM', '12 AM', '1 AM', '2 AM',
 ]);
 return {dialog,rawRequests,activeVerification,setOnline};
}
for(const [width,height] of [[1340,800],[1280,720]])test(`experimental comparisons use disclosure and preserve the forecast ${width}x${height}`,async({page},info)=>{
 const {dialog,rawRequests,activeVerification}=await open(page,width,height);expect(await activeVerification()).toEqual([]);const summary=dialog.getByText('Local forecast comparisons · experimental',{exact:true});await expect(summary).toBeVisible();await summary.focus();await page.keyboard.press('Enter');
 await expect(dialog.getByText('Raw rain interval means',{exact:true})).toBeVisible();await expect(dialog.getByText(/No supported local rain probability/)).toBeVisible();await expect(dialog.getByText(/Training-only climatology/)).toBeVisible();await expect(dialog.getByText(/local coverage not yet verified/i).first()).toBeVisible();await expect(dialog.locator('.hour-temp').first()).toHaveText('70°');
 expect(await activeVerification()).toEqual(['forecast-verification-0']);expect(rawRequests).toEqual([]);await expect(dialog.locator('.forecast-shadow-body')).toBeVisible();await dialog.screenshot({path:info.outputPath('experimental-details.png')});
 const size=await dialog.evaluate(e=>({sw:e.scrollWidth,cw:e.clientWidth,sh:e.scrollHeight,ch:e.clientHeight}));expect(size.sw).toBeLessThanOrEqual(size.cw);expect(size.sh).toBeLessThanOrEqual(size.ch);
 await page.setViewportSize({width:width-40,height});await expect(summary).toBeVisible();await page.keyboard.press('Escape');await expect(dialog).toBeHidden();
});
for(const mode of ['stale','malformed','offline'])test(`${mode} optional comparison preserves raw forecast`,async({page})=>{const {dialog}=await open(page,1280,720,mode);await dialog.getByText('Local forecast comparisons · experimental',{exact:true}).click();await expect(dialog.getByText('Rain interval comparison unavailable',{exact:true})).toBeVisible();await expect(dialog.locator('.hour-temp').first()).toHaveText('70°');});
test('offline and reconnect do not keep a withdrawn optional report',async({page})=>{const {dialog,setOnline}=await open(page,1280,720);await dialog.getByText('Local forecast comparisons · experimental',{exact:true}).click();await expect(dialog.getByText('Raw rain interval means',{exact:true})).toBeVisible();await setOnline(false);await expect(dialog.getByText('Rain interval comparison unavailable',{exact:true})).toBeVisible();await setOnline(true);await expect(dialog.getByText('Raw rain interval means',{exact:true})).toBeVisible();});

test('waiting for optional server presentation preserves the primary forecast',async({page})=>{
 const {dialog,setOnline}=await open(page,1280,720,'loading');
 await dialog.locator('.forecast-verification summary').tap();
 await expect(dialog.locator('.forecast-verification > p[role=status]').filter({hasText:'Forecast comparisons unavailable'})).toBeVisible();
 await expect(dialog.locator('.hour-temp').first()).toHaveText('70°');
 await setOnline(true);
 await expect(dialog.getByText('Raw rain interval means',{exact:true})).toBeVisible();
 await expect(dialog.locator('.hour-temp').first()).toHaveText('70°');
});
test('zero rain is omitted while a missing rain head stays unavailable',async({page})=>{
 const {dialog}=await open(page,1280,720,'zero-null');
 const summary=dialog.locator('.forecast-verification summary');
 await summary.tap();
 await expect(dialog.locator('dl div').filter({has:page.locator('dt',{hasText:'Total'})}).locator('dd')).toHaveCount(0);
 await expect(dialog.locator('dl div').filter({has:page.locator('dt',{hasText:'IMERG'})}).locator('dd')).toHaveText('unavailable');
 const select=dialog.getByRole('combobox',{name:'Rain comparison interval'});
 for(const control of [summary,select])expect((await control.boundingBox()).height).toBeGreaterThanOrEqual(44);
 await expect(dialog.getByText(/No supported local rain probability/)).toBeVisible();
});
test('closing experimental details releases its stream and reopening gets the current projection',async({page})=>{
 const {dialog,rawRequests,activeVerification,setOnline}=await open(page,1280,720);
 const summary=dialog.locator('.forecast-verification summary');
 await summary.tap();await expect(dialog.getByText('Raw rain interval means',{exact:true})).toBeVisible();
 await summary.tap();await expect(dialog.locator('.forecast-shadow-body')).toHaveCount(0);
 await expect.poll(activeVerification).toEqual([]);
 await setOnline(false);
 await summary.tap();
 await expect(dialog.getByText('Rain interval comparison unavailable',{exact:true})).toBeVisible();
 await expect.poll(activeVerification).toEqual(['forecast-verification-0']);
 expect(rawRequests).toEqual([]);
});
