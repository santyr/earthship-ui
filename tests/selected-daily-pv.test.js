import {it,expect,afterEach} from 'vitest';
import {readFileSync} from 'node:fs';
import {mkdtemp,chmod,writeFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';import {join} from 'node:path';import {createServer} from 'node:http';
import {parseHouseholdState} from '../src/lib/household/state.js';
import {selectedDailyPv,validSelectedDailyPv,selectedPvMidnight} from '../src/lib/energy/selectedDailyPv.js';
import {parseDailyPvPotential} from '../src/lib/energy/dailyPvPotential.js';
import {householdObservationPlugin} from '../src/lib/household/observationServer.js';
const raw=readFileSync('tests/fixtures/shared-state-full-forecast.json','utf8'),now=Date.parse('2026-10-31T12:01:00Z');
const cleanup=[];afterEach(async()=>{for(const f of cleanup.splice(0).reverse())await f();});
it('projects only selected coverage, preserves frozen lineage and expiry and distinguishes partial dates',async()=>{
 const state=await parseHouseholdState(raw,{nowMs:now});expect(state).not.toBeNull();const before=JSON.stringify(state),v=selectedDailyPv(state,{nowMs:now});
 expect(validSelectedDailyPv(v,{nowMs:now})).toBe(true);expect(parseDailyPvPotential(JSON.stringify(v),{nowMs:now})).toEqual(v);
 expect(v.bundleId).toBe(state.forecast.bundle_id);expect(v.inputSnapshotId).toBe(state.forecast.input_snapshot_id);expect(v.generatedAt).toBe(state.forecast.origin);
 expect(v.days[0].status).toBe('available');expect(v.days[1].status).toBe('unavailable');expect(v.days[1].potentialKwh).toBeNull();expect(v.days[1].coveredKwh).toBeGreaterThan(0);
 const selected=state.forecast.products.find(p=>p.target==='potential_pv').intervals.reduce((a,r)=>a+r.value,0);
 expect(v.days.reduce((a,d)=>a+(d.coveredKwh??0),0)).toBeCloseTo(selected,10);
 expect(selectedDailyPv(state,{nowMs:Date.parse(v.validUntil)})).toBeNull();expect(parseDailyPvPotential(JSON.stringify(v),{nowMs:Date.parse(v.validUntil)})).toBeNull();expect(JSON.stringify(state)).toBe(before);
});
it.each(['authority','unknownAsZero','extension','units','future'])('refuses invalid selected daily view: %s',async damage=>{
 const v=selectedDailyPv(await parseHouseholdState(raw,{nowMs:now}),{nowMs:now});
 if(damage==='authority')v.automatic_actuation=true;
 if(damage==='unknownAsZero')v.days[1].potentialKwh=0;
 if(damage==='extension')v.days[1].status='available';
 if(damage==='units')v.distribution='assumed_daily_mean';
 if(damage==='future')v.generatedAt='2099-01-01T00:00:00Z';
 expect(parseDailyPvPotential(JSON.stringify(v),{nowMs:now})).toBeNull();
});
async function endpoint(content=raw){
 const dir=await mkdtemp(join(tmpdir(),'selected-daily-'));await chmod(dir,0o700);cleanup.push(()=>rm(dir,{recursive:true,force:true}));const path=join(dir,'current.json');await writeFile(path,content,{mode:0o600});let at=now,handler;
 householdObservationPlugin({householdStatePath:path,dailyPvCachePath:join(dir,'never-read-legacy.json'),sharedStateEnabled:true,now:()=>at}).configureServer({middlewares:{use(fn){handler=fn;}}});
 const server=createServer((req,res)=>handler(req,res,()=>res.writeHead(404).end()));await new Promise(r=>server.listen(0,'127.0.0.1',r));cleanup.push(()=>new Promise(r=>{server.close(r);server.closeAllConnections();}));
 return {url:`http://127.0.0.1:${server.address().port}/api/daily-pv-potential`,expire(){at=Date.parse(JSON.parse(raw).forecast.valid_until);}};
}
it('existing shared-mode endpoint reads only committed state and expires without a legacy fallback',async()=>{
 const e=await endpoint();const response=await fetch(e.url);expect(response.status).toBe(200);expect(response.headers.get('cache-control')).toBe('no-store');const v=await response.json();expect(v.schema).toBe('earthship-daily-pv-potential/v5');
 expect((await fetch(e.url,{method:'POST'})).status).toBe(405);expect((await fetch(e.url+'?file=x')).status).toBe(400);
 e.expire();expect((await fetch(e.url)).status).toBe(503);
});
it('corrupt shared state never selects a legacy daily view',async()=>{
 const e=await endpoint(raw.replace('"state_id":"','"state_id":"f'));expect((await fetch(e.url)).status).toBe(503);
});

it('uses exact Denver local midnight across both DST transitions',()=>{
 expect(selectedPvMidnight('2026-11-02')-selectedPvMidnight('2026-11-01')).toBe(25*3600000);
 expect(selectedPvMidnight('2026-03-09')-selectedPvMidnight('2026-03-08')).toBe(23*3600000);
});
