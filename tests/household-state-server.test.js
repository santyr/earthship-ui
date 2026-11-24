import {it,expect} from 'vitest';
import {mkdtemp,chmod,writeFile,rm,readFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createServer} from 'node:http';
import {householdObservationPlugin} from '../src/lib/household/observationServer.js';
it('serves only committed bounded GET bytes with unchanged clocks and refuses mutation',async()=>{
 const root=await mkdtemp(join(tmpdir(),'shared-state-'));await chmod(root,0o700);const path=join(root,'current.json');const raw=await readFile(new URL('./fixtures/shared-state.json',import.meta.url),'utf8');await writeFile(path,raw,{mode:0o600});let handler;
 householdObservationPlugin({householdStatePath:path,now:()=>Date.parse('2026-10-31T12:01:00Z')}).configureServer({middlewares:{use(fn){handler=fn;}}});
 const server=createServer((req,res)=>handler(req,res,()=>res.writeHead(404).end()));await new Promise(r=>server.listen(0,'127.0.0.1',r));const url=`http://127.0.0.1:${server.address().port}/api/household-state`;
 try{
  const response=await fetch(url);expect(response.status).toBe(200);expect(await response.text()).toBe(raw);
  expect((await fetch(url,{method:'POST'})).status).toBe(405);expect((await fetch(url+'?file=x')).status).toBe(400);
  await writeFile(path,raw.replace('"event_count":0','"event_count":1'));expect((await fetch(url)).status).toBe(503);
 }finally{await new Promise(r=>{server.close(r);server.closeAllConnections();});await rm(root,{recursive:true});}
});
