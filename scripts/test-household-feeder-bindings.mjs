import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {analyzeItemBindings} from './household-consumer-bindings.mjs';
const legacy=await readFile(new URL('../openhab/rules/feeder-owner.js',import.meta.url),'utf8');
const fixture=await readFile(new URL('../tests/fixtures/consumer-sources/feeder-v2-installed-source.txt',import.meta.url),'utf8');
const variants=[{uid:'88bd9ec4de',source:legacy,actuator:'Goat_Plugs_Outlet2_Switch',counter:'GoatFeedings',request:'GoatFeeder_ManualRequest',result:'GoatFeeder_ManualResult',ledger:'GoatFeeder_ManualRequest'},
 {uid:'lightning_goats_owner_v2_fixture',source:fixture,actuator:'LightningGoatsOwnerV2TestActuator',counter:'LightningGoatsOwnerV2TestCounter',request:'LightningGoatsOwnerV2TestRequest',result:'LightningGoatsOwnerV2TestResult',ledger:'LightningGoatsOwnerV2TestLedger'}];
const items=variants.flatMap(v=>[{name:v.actuator,type:'Switch'},{name:v.counter,type:'Number'},
 ...[...new Set([v.request,v.result,v.ledger])].map(name=>({name,type:'String'}))]);
const review=async(v,text=v.source,metadata=items)=>(await import('./household-feeder-bindings.mjs')).reviewFeederBindings(text,{uid:v.uid,items:metadata});

test('legacy feeder captured and nullable receiver targets stay fixed',async()=>{
 const v=variants[0],r=await review(v);assert.equal(r.unresolved.length,0);
 for(const line of [254,381,385])assert.deepEqual(r.operations.filter(x=>x.line===line&&x.operation==='sendCommand').map(x=>x.item),[v.actuator]);
 assert.deepEqual(r.operations.filter(x=>x.line===389&&x.operation==='postUpdate').map(x=>x.item),[v.counter]);
 for(const line of [378,386,391])assert(r.operations.some(x=>x.line===line&&x.operation==='state_read'&&x.item===v.counter));
});
test('v2 fixture ledger and actuator keep their separate namespace',async()=>{
 const v=variants[1],r=await review(v);assert.equal(r.unresolved.length,0);
 assert.deepEqual(r.operations.filter(x=>x.line===195&&x.operation==='postUpdate').map(x=>x.item),[v.ledger]);
 for(const line of [262,361,370])assert.deepEqual(r.operations.filter(x=>x.line===line&&x.operation==='sendCommand').map(x=>x.item),[v.actuator]);
 for(const line of [156,201,208])assert(r.operations.some(x=>x.line===line&&x.operation==='state_read'&&x.item===v.ledger));
 assert(!r.operations.some(x=>variants[0].actuator===x.item));
});
test('feeder UID and exact source cannot transfer receiver evidence across variants',async()=>{
 await assert.rejects(()=>review(variants[0],fixture),/Unsupported/);await assert.rejects(()=>review(variants[1],legacy),/Unsupported/);
 for(const uid of ['unknown','__proto__',null])await assert.rejects(async()=>
  (await import('./household-feeder-bindings.mjs')).reviewFeederBindings(legacy,{uid,items}),/Unsupported/);
});
test('feeder review preserves ordinary operations/dependencies and adds omitted receiver reads',async()=>{
 for(const v of variants){
  const ordinary=analyzeItemBindings(v.source,{itemNames:items.map(x=>x.name)}),r=await review(v);
  assert.deepEqual(r.operations.slice(0,ordinary.operations.length),ordinary.operations);
  for(const field of ['moduleReferences','hostReferences','loaderProbes','unresolvedModuleReferences','inactiveOperations'])assert.deepEqual(r[field],ordinary[field]);
  assert.equal(r.operations.length-ordinary.operations.length,7);
  assert(r.operations.slice(ordinary.operations.length).every(x=>x.bindings[0].reviewedSourceSha256===r.sourceSha256));
 }
});
test('legacy and v2 receipt and counter-check semantics are preserved separately',async()=>{
 const a=await review(variants[0]),b=await review(variants[1]);
 assert.equal(a.ledgerVersion,'feeder-request-ledger/v1');assert.equal(b.ledgerVersion,'feeder-request-ledger/v2');
 assert.equal(a.receiverBindings.ledgerItem,variants[0].request);assert.equal(b.receiverBindings.ledgerItem,variants[1].ledger);
 assert.equal(a.preservedSourceBoundaries.counterCheckKind,'finite_number');
 assert.equal(b.preservedSourceBoundaries.counterCheckKind,'nonnegative_safe_integer_below_max');
});
test('feeder review refuses changed target aliases commands and pulse timing',async()=>{
 for(const v of variants)for(const [a,b] of [[v.actuator,'OtherActuator'],[v.counter,'OtherCounter'],
  ["actuator.sendCommand('ON')","actuator.sendCommand('OFF')"],['now().plusSeconds(1)','now().plusSeconds(2)']])
  await assert.rejects(()=>review(v,v.source.replaceAll(a,b)),/Unsupported/);
});
test('feeder review refuses added callers escapes and weakened v2 ownership checks',async()=>{
 for(const v of variants)for(const suffix of ['\n','\nuse(actuator);',"\nsafeOff(items.getItem('OtherActuator'));"])
  await assert.rejects(()=>review(v,v.source+suffix),/Unsupported/);
 await assert.rejects(()=>review(variants[1],fixture.replace('cache.shared.get(BUSY_KEY) !== guard || guard.get() !== token','false')),/Unsupported/);
});
test('feeder review requires actual String/Switch/Number declarations for each variant',async()=>{
 for(const v of variants)for(const item of items.filter(x=>[v.actuator,v.counter,v.request,v.result,v.ledger].includes(x.name))){
  await assert.rejects(()=>review(v,v.source,items.filter(x=>x!==item)),/Unsupported/);
  await assert.rejects(()=>review(v,v.source,items.map(x=>x===item?{...x,type:'Contact'}:x)),/Unsupported/);
 }
});
test('feeder source and metadata bounds remain explicit',async()=>{
 for(const v of variants)for(const metadata of [null,[...items,items[0]],[...items,{name:'bad/name',type:'String'}],
  [...items,{name:'Unused',type:null}],Array.from({length:4097},(_,i)=>({name:'I'+i,type:'String'}))])
  await assert.rejects(()=>review(v,v.source,metadata),/Unsupported/);
 await assert.rejects(()=>review(variants[0],'x'.repeat(524289)),/Unsupported/);
});
test('feeder review executes no pulse and grants no fixture-isolation or physical authority',async()=>{
 globalThis.feederReviewExecuted=false;
 for(const v of variants){
  await assert.rejects(()=>review(v,'globalThis.feederReviewExecuted=true;'+v.source),/Unsupported/);
  const r=await review(v);for(const key of ['targetCodeExecuted','commandsSent','intrinsicRuntimeQualified',
   'executionEligibilityQualified','physicalActionQualified','physicalLinkageQualified','retirementAuthorized'])assert.equal(r[key],false);
 }
 assert.equal(globalThis.feederReviewExecuted,false);delete globalThis.feederReviewExecuted;
});
