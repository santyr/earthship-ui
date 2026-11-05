import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {analyzeItemBindings} from './household-consumer-bindings.mjs';
const source=await readFile(new URL('../openhab/rules/night-load-owner.js',import.meta.url),'utf8');
const devices=['Dish_Washer_Power','ShurefloPump_Power','Goat_Plugs_Outlet1_Switch'];
const switches=[...devices,'OverrideSwitch','FeederOverride'];
const strings=['NightLoadOverride_Request','NightLoadOverride_Result','NightLoadDevice_Request','NightLoadDevice_Result'];
const items=[...switches.map(name=>({name,type:'Switch'})),...strings.map(name=>({name,type:'String'}))];
const review=async(text=source,metadata=items)=>(await import('./household-night-load-bindings.mjs')).reviewNightLoadBindings(text,{items:metadata});

test('night-load review closes matrix and selected-device Item targets',async()=>{
 const r=await review();assert.equal(r.unresolved.length,0);
 for(const operation of ['lookup','state_read'])assert.deepEqual(r.operations.filter(x=>x.line===194&&x.operation===operation).map(x=>x.item),switches);
 for(const operation of ['lookup','sendCommand']){
  assert.deepEqual(r.operations.filter(x=>x.line===592&&x.operation===operation).map(x=>x.item),devices.slice(0,2));
  assert.deepEqual(r.operations.filter(x=>x.line===596&&x.operation===operation).map(x=>x.item),[devices[1]]);
  assert.deepEqual(r.operations.filter(x=>x.line===856&&x.operation===operation).map(x=>x.item),devices);
 }
});
test('override matrices remain distinct from manual camera commands and coupling reads',async()=>{
 const r=await review();
 assert.deepEqual(r.matrices.ON.map(x=>[x.item,x.command]),[[devices[0],'OFF'],[devices[1],'OFF']]);
 assert.deepEqual(r.matrices.OFF.map(x=>[x.item,x.command]),[[devices[1],'ON']]);
 assert.deepEqual(r.deviceSelection.allowedCommands,['ON','OFF']);
 assert.equal(r.deviceSelection.ownKeyGuardLine,279);assert.equal(r.deviceSelection.parsedRequestLine,761);
 assert(!r.operations.some(x=>x.item==='FeederOverride'&&['sendCommand','postUpdate'].includes(x.operation)));
});
test('night-load review preserves every ordinary operation and dependency record',async()=>{
 const ordinary=analyzeItemBindings(source,{itemNames:items.map(x=>x.name)}),r=await review();
 assert.deepEqual(r.operations.slice(0,ordinary.operations.length),ordinary.operations);
 for(const key of ['moduleReferences','hostReferences','loaderProbes','unresolvedModuleReferences','inactiveOperations'])assert.deepEqual(r[key],ordinary[key]);
 const newOps=r.operations.slice(ordinary.operations.length);assert.equal(newOps.length,22);
 assert(newOps.every(x=>x.installed&&x.bindings[0].reviewedSourceSha256===r.sourceSha256));
});
test('night-load review refuses changed selector guards and command paths',async()=>{
 for(const [from,to] of [['!Object.prototype.hasOwnProperty.call(DEVICE_ITEMS, parsed.device)','false'],
  ['device: parsed.device,',"device: 'arbitrary',"],['items.getItem(DEVICE_ITEMS[request.device]).sendCommand(request.command)',"items.getItem(request.device).sendCommand(request.command)"],
  ["['ShurefloPump_Power', 'ON']","['Goat_Plugs_Outlet1_Switch', 'ON']"]])
  await assert.rejects(()=>review(source.replace(from,to)),/Unsupported/);
});
test('night-load review refuses mutations aliases escaped maps and unreviewed bytes',async()=>{
 for(const suffix of ['\n',"\nDEVICE_ITEMS.dishwasher='Other';",'\nexport {DEVICE_ITEMS};','\nuse(ON_MATRIX);'])
  await assert.rejects(()=>review(source+suffix),/Unsupported/);
});
test('night-load review requires all declared Switch and JSON Item contracts',async()=>{
 for(const item of items){
  await assert.rejects(()=>review(source,items.filter(x=>x!==item)),/Unsupported/);
  await assert.rejects(()=>review(source,items.map(x=>x===item?{...x,type:'Contact'}:x)),/Unsupported/);
 }
});
test('night-load metadata identities and source bounds remain explicit',async()=>{
 for(const metadata of [null,[...items,items[0]],[...items,{name:'bad/name',type:'String'}],[...items,{name:'Unused',type:null}],Array.from({length:4097},(_,i)=>({name:'I'+i,type:'String'}))])
  await assert.rejects(()=>review(source,metadata),/Unsupported/);
 await assert.rejects(()=>review('x'.repeat(524289)),/Unsupported/);
});
test('night-load review cannot execute supplied controller code',async()=>{
 globalThis.nightLoadReviewExecuted=false;
 await assert.rejects(()=>review('globalThis.nightLoadReviewExecuted=true;'+source),/Unsupported/);
 assert.equal(globalThis.nightLoadReviewExecuted,false);delete globalThis.nightLoadReviewExecuted;
});
test('reviewed target inventory grants neither loaded-runtime nor physical command authority',async()=>{
 const r=await review();
 assert.equal(r.targetCodeExecuted,false);assert.equal(r.executionEligibilityQualified,false);
 assert.equal(r.intrinsicRuntimeQualified,false);assert.equal(r.commandsSent,false);
 assert.equal(r.physicalActionQualified,false);assert.equal(r.retirementAuthorized,false);
});
