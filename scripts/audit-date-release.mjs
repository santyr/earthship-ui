import {build} from 'vite';
import {createHash} from 'node:crypto';
import {mkdir,writeFile,readFile,readdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {inspectBrowserModules} from './browser-presentation-boundary.mjs';
import {verifyBuildIdentity} from '../src/server/buildIdentity.js';
import {RELEASE_MODES} from '../src/lib/releaseMode.js';

// Run inside the household resource guard. All compiler pools are bounded before
// this module imports Vite; no live runtime, credentials or release selector used.
const destination=process.argv[2];
if(!destination)throw Error('Usage: audit-presentation-build.mjs EVIDENCE_DIRECTORY');
const root=process.cwd(),directory=resolve(destination);
await mkdir(dirname(directory),{recursive:true});
// Every attempt gets a fresh evidence directory; never replace an old build.
await mkdir(directory);
const reports=[];
for(const shared of ['true'])for(const releaseMode of ['safe-compat']){
 process.env.VITE_HOUSEHOLD_SHARED_STATE=shared;process.env.RELEASE_MODE=releaseMode;
 const label=`${releaseMode}-shared-${shared}`,outDir=resolve(directory,label);let report;
 // Bind input bytes before compilation and verify after compilation. The
 // resulting module hashes let release packaging refuse stale browser assets.
 const sourceBefore=new Map();
 const buildToolSha256=Object.fromEntries(await Promise.all(['vite.config.js','scripts/svelte-event-lifecycle.mjs'].map(async path=>[path,createHash('sha256').update(await readFile(resolve(root,path))).digest('hex')])));
 const {BROWSER_MODULE_ROLES}=await import('./browser-presentation-boundary.mjs');
 for(const path of Object.keys(BROWSER_MODULE_ROLES))sourceBefore.set(path,createHash('sha256').update(await readFile(resolve(root,path))).digest('hex'));
 await build({configLoader:'runner',build:{outDir,emptyOutDir:true},plugins:[{
  name:'audit-emitted-presentation-boundary',
  generateBundle(_options,bundle){
   const chunks=Object.values(bundle).filter(asset=>asset.type==='chunk');
   const inspected=inspectBrowserModules([...new Set(chunks.flatMap(chunk=>Object.keys(chunk.modules)))],root,{sharedStateEnabled:shared==='true'});
   report={schema:'earthship-browser-build-boundary/v1',releaseMode,sharedStateEnabled:shared==='true',
    scope:'all compiler-emitted JavaScript chunks, including inactive routes and dynamic imports; source classification, not runtime profile',
    ...inspected,chunks:chunks.map(chunk=>({file:chunk.fileName,bytes:Buffer.byteLength(chunk.code),sha256:createHash('sha256').update(chunk.code).digest('hex'),modules:Object.keys(chunk.modules).map(id=>id.startsWith(root+'/')?id.slice(root.length+1):id).sort()}))};
   if(inspected.forbidden.length)this.error('Browser calculation boundary failed: '+inspected.forbidden.join(', '));
   if(!inspected.local.length)this.error('No compiler application modules available for audit');
  },
 }]});
 if(!report)throw Error('Compiler omitted bundle audit');
 // Later Vite output hooks can finalize entry code after generateBundle.
 // Keep compiler module membership, but bind deployable bytes after writing.
 report.files={};
 async function outputFiles(directory,prefix=''){
  for(const entry of await readdir(directory,{withFileTypes:true})){
   const path=prefix+entry.name;
   if(entry.isDirectory())await outputFiles(resolve(directory,entry.name),path+'/');
   else{
    if(!entry.isFile()||Object.keys(report.files).length>=1024)throw Error('Invalid built asset inventory');
    const bytes=await readFile(resolve(directory,entry.name));
    if(bytes.length>32*1024*1024)throw Error('Built asset exceeds serving bound');
    report.files[path]={bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')};
   }
  }
 }
 await outputFiles(outDir);
 for(const chunk of report.chunks){
  chunk.generatedSha256=chunk.sha256;chunk.generatedBytes=chunk.bytes;
  Object.assign(chunk,report.files[chunk.file]);
 }
 report.sourceSha256={};
 for(const {path} of report.local){
  const hash=createHash('sha256').update(await readFile(resolve(root,path))).digest('hex');
  if(hash!==sourceBefore.get(path))throw Error('Browser source changed during build: '+path);
  report.sourceSha256[path]=hash;
 }
 report.buildIdentity=await verifyBuildIdentity(outDir,releaseMode,shared==='true');
 report.frameworkLifecycle=JSON.parse(await readFile(resolve(outDir,'framework-lifecycle.json'),'utf8'));
 if(report.frameworkLifecycle.schema!=='earthship-framework-event-lifecycle/v1'||!report.frameworkLifecycle.applied||report.frameworkLifecycle.adapterSha256!==buildToolSha256['scripts/svelte-event-lifecycle.mjs'])throw Error('Framework adaptation custody mismatch');
 for(const [path,pin]of Object.entries(buildToolSha256))if(createHash('sha256').update(await readFile(resolve(root,path))).digest('hex')!==pin)throw Error('Build tool changed during compilation: '+path);
 report.buildToolSha256=buildToolSha256;
 await writeFile(resolve(directory,label+'.json'),JSON.stringify(report,null,2)+'\n');reports.push({releaseMode,sharedStateEnabled:shared==='true',moduleCount:report.local.length,chunks:report.chunks.length,forbidden:report.forbidden});
}
await writeFile(resolve(directory,'summary.json'),JSON.stringify({at:new Date().toISOString(),reports},null,2)+'\n');
console.log(JSON.stringify(reports));
