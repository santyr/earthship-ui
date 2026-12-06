import {afterEach,it,expect} from 'vitest';
import original from './fixtures/weather-production.json';
import emission from './fixtures/weather-production-view-receipt.json';
import {mkdtemp,writeFile,chmod,symlink,rm,mkdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createServer,request} from 'node:http';
import {readFileSync} from 'node:fs';
const originalRaw=readFileSync(new URL('./fixtures/weather-production.json',import.meta.url),'utf8');
import {householdObservationPlugin} from '../src/lib/household/observationServer.js';
const disposals=[];afterEach(async()=>{for(const fn of disposals.splice(0).reverse())await fn()});
async function endpoint(change=async()=>{}){
 const root=await mkdtemp(join(tmpdir(),'weather-production-'));await chmod(root,0o700);disposals.push(()=>rm(root,{recursive:true,force:true}));
 const file=join(root,'production-forecast.json');await writeFile(file,originalRaw,{mode:0o600});const emissions=join(root,'production-views');await mkdir(emissions,{mode:0o700});await writeFile(join(emissions,'view-'+original.report_sha256+'.json'),JSON.stringify(emission),{mode:0o600});await change(file,root);
 let handler;householdObservationPlugin({weatherProductionPath:file,now:()=>Date.parse(original.published_at)+1000}).configureServer({middlewares:{use(fn){handler=fn}}});
 const server=createServer((req,res)=>handler(req,res,()=>res.writeHead(404).end()));await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 disposals.push(()=>new Promise(resolve=>{server.close(resolve);server.closeAllConnections()}));return 'http://127.0.0.1:'+server.address().port;
}
function requestFixture(url, options) {
 return new Promise((resolve, reject) => {
  const req = request(url, options, response => {
   const chunks = [];
   response.on('data', chunk => chunks.push(chunk));
   response.on('error', reject);
   response.on('end', () => resolve(new Response(Buffer.concat(chunks), {
    status: response.statusCode, headers: response.headers,
   })));
  });
  req.on('error', reject);
  req.end();
 });
}
it('serves a fixed GET-only production view without browser-selected paths',async()=>{
 const base=await endpoint(),response=await requestFixture(base+'/api/weather-production');expect(response.status).toBe(200);expect(await response.json()).toEqual(original);
 expect(response.headers.get('cache-control')).toBe('no-store');
 expect((await requestFixture(base+'/api/weather-production?file=/etc/passwd')).status).toBe(400);
 expect((await requestFixture(base+'/api/weather-production',{method:'POST'})).status).toBe(405);
 expect((await requestFixture(base+'/api/weather-production/other')).status).toBe(404);
});
it.each(['missing','symlink','permissions','private','stale','oversize','duplicate','unconfirmed','wrong-emission','changed-values','bom'])('withholds %s optional state without disclosing private contents',async damage=>{
 const base=await endpoint(async(file,root)=>{
  if(damage==='missing')await rm(file);
  if(damage==='bom')await writeFile(file,'\ufeff'+originalRaw);
  if(damage==='unconfirmed')await rm(join(root,'production-views','view-'+original.report_sha256+'.json'));
  if(damage==='wrong-emission')await writeFile(join(root,'production-views','view-'+original.report_sha256+'.json'),JSON.stringify({...emission,report_sha256:'f'.repeat(64)}));
  if(damage==='permissions')await chmod(file,0o644);
  if(damage==='symlink'){const target=join(root,'private.json');await writeFile(target,'operator-private');await rm(file);await symlink(target,file)}
  if(damage==='oversize')await writeFile(file,'x'.repeat(512*1024+1));
  if(['private','stale','duplicate','changed-values'].includes(damage)){
   const p=structuredClone(original);if(damage==='changed-values')p.rows[0].raw.mean+=1;if(damage==='private')p.source_originals={private_path:'operator-private'};if(damage==='stale')p.valid_until=p.generated_at;
   let raw=JSON.stringify(p);if(damage==='duplicate')raw=raw.replace('{','{"rows":[],');await writeFile(file,raw);
  }
 });
 const response=await requestFixture(base+'/api/weather-production');expect(response.status).toBe(503);expect(await response.json()).toEqual({status:'unavailable'});
});
