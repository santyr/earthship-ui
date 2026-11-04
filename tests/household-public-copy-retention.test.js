import {afterEach,expect,it,vi} from 'vitest';
import {mkdtemp,chmod,mkdir,writeFile,readFile,rm,rename,utimes} from 'node:fs/promises';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {createServer} from 'node:http';
import {householdObservationPlugin} from '../src/lib/household/observationServer.js';

const trace=vi.hoisted(()=>({active:false,current:null,paths:[],afterOpen:null}));
vi.mock('node:fs/promises',async importOriginal=>{
 const actual=await importOriginal();const wrapped={...actual};
 for(const name of ['open','stat','lstat','realpath'])wrapped[name]=async(...args)=>{
  if(trace.active)trace.paths.push(String(args[0]));
  const value=await actual[name](...args);
  if(name==='open'&&String(args[0])===trace.current&&trace.afterOpen){
   const callback=trace.afterOpen;trace.afterOpen=null;await callback();
  }
  return value;
 };
 return wrapped;
});

const disposals=[];
afterEach(async()=>{
 trace.active=false;trace.afterOpen=null;trace.current=null;trace.paths=[];
 for(const dispose of disposals.splice(0).reverse())await dispose();
});
async function endpoint(){
 const root=await mkdtemp(join(tmpdir(),'shared-public-copy-'));await chmod(root,0o700);
 disposals.push(()=>rm(root,{recursive:true,force:true}));
 const current=join(root,'current.json');
 const raw=await readFile(new URL('./fixtures/shared-state-full-forecast.json',import.meta.url),'utf8');
 await writeFile(current,raw,{mode:0o600});
 let handler;
 householdObservationPlugin({householdStatePath:current,sharedStateEnabled:true,
  dailyPvCachePath:join(root,'absent-legacy-pv.json'),now:()=>Date.parse('2026-10-31T12:01:00Z')})
  .configureServer({middlewares:{use(fn){handler=fn;}}});
 const server=createServer((req,res)=>handler(req,res,()=>res.writeHead(404).end()));
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 disposals.push(()=>new Promise(resolve=>{server.close(resolve);server.closeAllConnections();}));
 return {root,current,raw,base:`http://127.0.0.1:${server.address().port}`};
}
function onlyPublicCopyAndParent(fixture){
 expect(trace.paths.length).toBeGreaterThan(0);
 expect(new Set(trace.paths)).toEqual(new Set([fixture.current,fixture.root]));
}
const routes=['/api/household-state','/api/daily-pv-potential'];

it.each(routes)('%s needs only the current copy, with all archive originals absent',async route=>{
 const fixture=await endpoint();trace.current=fixture.current;trace.active=true;
 const response=await fetch(fixture.base+route);expect(response.status).toBe(200);
 const raw=await response.text();
 if(route==='/api/household-state')expect(raw).toBe(fixture.raw);
 else expect(JSON.parse(raw).schema).toBe('earthship-daily-pv-potential/v5');
 onlyPublicCopyAndParent(fixture);
});

it.each(routes)('%s survives unrelated archived-object removal during an open read',async route=>{
 const fixture=await endpoint();const objects=join(fixture.root,'objects');
 await mkdir(objects,{mode:0o700});const old=join(objects,'old.json');
 await writeFile(old,'{"archived":true}',{mode:0o600});
 const before=await fetch(fixture.base+route);expect(before.status).toBe(200);const original=await before.text();
 trace.current=fixture.current;trace.active=true;trace.afterOpen=()=>rm(old);
 const response=await fetch(fixture.base+route);expect(response.status).toBe(200);
 expect(await response.text()).toBe(original);expect(trace.afterOpen).toBeNull();
 onlyPublicCopyAndParent(fixture);
});

it.each(routes.flatMap(route=>['namespace','pointer'].map(damage=>({route,damage}))))(
 '$route refuses a concurrent $damage change and recovers without renewing clocks',async({route,damage})=>{
 const fixture=await endpoint();const objects=join(fixture.root,'objects');
 await mkdir(objects,{mode:0o700});const replacement=join(fixture.root,'replacement.json');
 await writeFile(replacement,fixture.raw,{mode:0o600});
 const before=await fetch(fixture.base+route);expect(before.status).toBe(200);const original=await before.text();
 trace.current=fixture.current;trace.active=true;trace.afterOpen=async()=>{
  if(damage==='namespace')await rm(objects,{recursive:true});
  else await rename(replacement,fixture.current);
  // Make the directory change deterministic even on coarse timestamp filesystems.
  await utimes(fixture.root,new Date(0),new Date(0));
 };
 const refused=await fetch(fixture.base+route);expect(refused.status).toBe(503);
 expect(await refused.json()).toEqual({status:'unavailable'});expect(trace.afterOpen).toBeNull();
 const recovered=await fetch(fixture.base+route);expect(recovered.status).toBe(200);
 expect(await recovered.text()).toBe(original);onlyPublicCopyAndParent(fixture);
});
