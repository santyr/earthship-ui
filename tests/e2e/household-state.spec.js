import {test,expect} from './fixture-test.js';
import {createServer} from './fixture-server.js';
import {readFile} from 'node:fs/promises';
let server,baseURL;
test.beforeAll(async()=>{server=await createServer({root:process.cwd(),logLevel:'error'});await server.listen();baseURL=server.resolvedUrls.local[0];});
test.afterAll(async()=>{await server?.close();});
for(const size of [{width:1340,height:800},{width:1280,height:720}])test(`shared Energy and Home keep one forecast authority ${size.width}`,async({page})=>{
 test.skip(process.env.VITE_HOUSEHOLD_SHARED_STATE!=='true','requires explicit shared-state fixture build');
 await page.setViewportSize(size);await page.clock.install({time:new Date('2026-10-31T12:01:00Z')});
 await page.addInitScript(()=>{window.EventSource=class{constructor(){setTimeout(()=>this.onopen?.({}),0);}close(){}};});
 const requests=[];page.on('request',r=>{if(new URL(r.url()).pathname.startsWith('/api/'))requests.push(new URL(r.url()).pathname);});
 const raw=await readFile(new URL('../fixtures/shared-state-weather-forecast.json',import.meta.url),'utf8');
 const shared=JSON.parse(raw);
 await page.route('**/api/household-state',r=>r.fulfill({contentType:'application/json',body:raw}));
 await page.route('**/config.json',r=>r.fulfill({json:{openhabUrl:'/fixture-openhab',apiToken:'fixture-only',staleBannerSeconds:90}}));
 await page.route('**/fixture-openhab/rest/items?*',r=>r.fulfill({json:[{name:'BMS_SOC',state:'85',type:'Number'},
  {name:'Forecast_Daily_JSON',type:'String',state:JSON.stringify([{d:'Today',hi:80,lo:50,p:0,w:1,pv:99},{d:'Tomorrow',hi:70,lo:45,p:0,w:3,pv:99}])},
  {name:'Forecast_Hourly_JSON',type:'String',state:JSON.stringify(Array.from({length:14},(_,i)=>({h:String(i),t:65,p:0,r:100,w:1})))}]}));
 await page.route('**/fixture-openhab/rest/things',r=>r.fulfill({json:[]}));
 await page.route('**/fixture-openhab/rest/persistence/items/**',r=>r.fulfill({json:{data:[]}}));
 await page.goto(baseURL+'#/energy');
 await expect(page.locator('.hero-trough')).toContainText('Predicted low SoC 9.0%');
 await expect(page.locator('.curtail-value')).toContainText('6.0');
 expect(requests.filter(p=>p==='/api/household-state')).toHaveLength(1);
 expect(requests.some(p=>['/api/household-energy-observation','/api/household-calibrated-energy-observation'].includes(p))).toBe(false);
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1);expect(overflow).toBe(false);
 await page.screenshot({path:test.info().outputPath(`shared-energy-${size.width}.png`)});
 await page.evaluate(()=>{location.hash='#/';});await expect(page.locator('.solar-sub')).toContainText('18.0 kWh potential left');
 await expect(page.locator('.home-grid')).toHaveAttribute('data-weather-id',shared.forecast.weather.weather_id);
 await expect(page.locator('.daily-forecast .day-icon svg')).toHaveCount(10);
 await expect(page.locator('.daily-forecast .day-icon svg').first()).toBeVisible();
 await expect(page.locator('.daily-forecast')).not.toContainText('PV ');
 expect(requests.filter(p=>p==='/api/household-state')).toHaveLength(1);
 await page.screenshot({path:test.info().outputPath(`shared-state-${size.width}.png`)});
 for(const route of ['weather','earthship','shades']){
  await page.evaluate(r=>{location.hash='#/'+r;},route);await expect(page.locator(route==='weather'?'.weather-grid':route==='earthship'?'.earthship-page':'.shades-page')).toBeVisible();
  if(route==='weather'){
   await expect(page.locator('.weather-grid')).toHaveAttribute('data-bundle-id',shared.forecast.bundle_id);
   await expect(page.locator('.daily-forecast .day-icon svg')).toHaveCount(10);
   await expect(page.locator('.hs-icon-col svg')).toHaveCount(14);
   await page.locator('.daily-forecast .forecast-day').first().click();
   await expect(page.locator('.weather-detail-panel')).toBeVisible();
   await expect(page.locator('.weather-detail-panel')).toHaveAttribute('data-weather-id',shared.forecast.weather.weather_id);
   await expect(page.locator('.weather-detail-hour svg').first()).toBeVisible();
   await expect(page.locator('.weather-detail-chart svg')).toBeVisible();
   await page.getByRole('button',{name:'Close weather detail',exact:true}).click();
  }
  if(route==='earthship'){
   await expect(page.locator('.thermal-model-card')).toHaveAttribute('data-state','ready');
   await page.locator('.thermal-model-card summary').click();
   await expect(page.locator('.thermal-model-plot [data-series="forecast-hallway"]')).toBeVisible();
   await expect(page.locator('.thermal-model-plot [data-series="forecast-mass"]')).toBeVisible();
   await expect(page.locator('.thermal-model-plot [data-series="forecast-interval"]')).toHaveCount(0);
   await page.locator('.thermal-model-card summary').click();
  }
 }
 expect(requests.filter(p=>p==='/api/household-state')).toHaveLength(1);
 const retired=['/api/household-observation','/api/household-energy-observation','/api/household-calibrated-energy-observation','/api/household-profiled-energy-observation','/api/daily-pv-potential','/api/weather-production','/api/weather-sensitivity','/api/household-advice'];
 expect(requests.filter(p=>retired.includes(p))).toEqual([]);
 await page.clock.fastForward(15*60*1000);await page.evaluate(()=>{location.hash='#/energy';});
 await expect(page.locator('.hero-trough')).toHaveText('Predicted low SoC unavailable');
});
