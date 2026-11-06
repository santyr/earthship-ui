import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {analyzeItemBindings} from './household-consumer-bindings.mjs';
const source=await readFile(new URL('../tests/fixtures/consumer-sources/southoutlet-installed-source.txt',import.meta.url),'utf8');
const pumps=['SouthOutlet_Outlet2_Switch','East_Bed_Socket_Outlet_2_Power'];
const types={DCData_Voltage:'Number:ElectricPotential',BMS_SOC_Evidence_JSON:'String',BMS_Comms_Status:'String',
 SouthOutlet_LowSocCutoff:'Number',SouthOutlet_Outlet2_Switch:'Switch',East_Bed_Socket_Outlet_2_Power:'Switch',
 SouthOutlet_LastAutoRun:'DateTime',SouthOutlet_AutoStatus:'String',SkyCondition:'String',Sun_Position_Elevation:'Number:Angle',
 SouthOutlet_ManualRequest:'String',SouthOutlet_ManualResult:'String',SouthOutlet_LastCycleStart:'DateTime',SouthOutlet_LastCycle:'String'};
const items=Object.entries(types).map(([name,type])=>({name,type}));
const stateNames=['DCData_Voltage','BMS_SOC_Evidence_JSON','BMS_Comms_Status','SouthOutlet_LowSocCutoff',...pumps,
 'SouthOutlet_LastAutoRun','SkyCondition','Sun_Position_Elevation','SouthOutlet_LastCycleStart'];
const review=async(text=source,metadata=items)=>(await import('./household-southoutlet-bindings.mjs')).reviewSouthOutletBindings(text,{items:metadata});

test('SouthOutlet state and command helpers retain their complete typed target domains',async()=>{
 const r=await review();assert.equal(r.unresolved.length,0);
 for(const op of ['lookup','state_read'])assert.deepEqual(r.operations.filter(x=>x.line===128&&x.operation===op).map(x=>x.item),stateNames);
 for(const op of ['lookup','sendCommand'])assert.deepEqual(r.operations.filter(x=>x.line===143&&x.operation===op).map(x=>x.item),pumps);
 assert(r.operations.filter(x=>x.operation==='sendCommand').every(x=>pumps.includes(x.item)));
});
test('both beginCycle callers use the closed two-pump selector and callbacks retain that receiver',async()=>{
 const r=await review();assert.deepEqual(r.pumpSelection.callerLines,[737,863]);
 assert.deepEqual(r.pumpSelection.argumentLines,[743,871]);assert.equal(r.pumpSelection.selectorLine,153);
 for(const [line,operation] of [[438,'sendCommand'],[571,'lookup'],[581,'sendCommand']])
  assert.deepEqual(r.operations.filter(x=>x.line===line&&x.operation===operation).map(x=>x.item),pumps);
 assert.deepEqual(r.pumpSelection.targets,pumps);
});
test('SouthOutlet exact-source review preserves every ordinary operation and dependency',async()=>{
 const ordinary=analyzeItemBindings(source,{itemNames:items.map(x=>x.name)}),r=await review();
 assert.deepEqual(r.operations.slice(0,ordinary.operations.length),ordinary.operations);
 for(const field of ['moduleReferences','hostReferences','loaderProbes','unresolvedModuleReferences','inactiveOperations'])assert.deepEqual(r[field],ordinary[field]);
 assert.equal(r.operations.length-ordinary.operations.length,30);
 assert(r.operations.slice(ordinary.operations.length).every(x=>x.bindings[0].reviewedSourceSha256===r.sourceSha256));
});
test('reviewed source retains the atomic receipt and actual timing rather than held SoC',async()=>{
 const r=await review();assert(!r.operations.some(x=>x.item==='BMS_SOC'));
 assert.equal(r.preservedSourceBoundaries.socEvidenceItem,'BMS_SOC_Evidence_JSON');
 assert.equal(r.preservedSourceBoundaries.cycleMsExpression,'15 * 60 * 1000');
 assert.equal(r.preservedSourceBoundaries.requiredGapMsExpression,'60 * 60 * 1000');
 assert.equal(r.preservedSourceBoundaries.timerOwnershipCheckLine,570);
});
test('older staged single-pump source cannot inherit the installed owner review',async()=>{
 const staged=await readFile(new URL('../openhab/rules/southoutlet-cycle.js',import.meta.url),'utf8');
 assert.notEqual(source,staged);await assert.rejects(()=>review(staged),/Unsupported/);
});
test('SouthOutlet review refuses changed targets selectors extra callers and dispatch',async()=>{
 for(const [a,b] of [[pumps[1],'OtherPump'],['pumpItem: selectedPumpItem(),',"pumpItem: 'OtherPump',"],
  ["command(pump, 'ON');","command(request.itemName, 'ON');"],['const pump = pumpItem || selectedPumpItem();','const pump = request.itemName;']])
  await assert.rejects(()=>review(source.replaceAll(a,b)),/Unsupported/);
 await assert.rejects(()=>review(source+"\nbeginCycle({pumpItem:'OtherPump'});"),/Unsupported/);
});
test('SouthOutlet review refuses receipt interlock timing and ownership edits',async()=>{
 for(const [a,b] of [['safeOffAllPumps();',''],['row.status !== \'valid\'','false'],['15 * 60 * 1000','5 * 60 * 1000'],
  ['if (cache.shared.get(BUSY_KEY) !== invocationToken) return;','']])
  await assert.rejects(()=>review(source.replaceAll(a,b)),/Unsupported/);
});
test('SouthOutlet review checks every Item declaration and its actual dimension',async()=>{
 for(const item of items){
  await assert.rejects(()=>review(source,items.filter(x=>x!==item)),/Unsupported/);
  await assert.rejects(()=>review(source,items.map(x=>x===item?{...x,type:'Contact'}:x)),/Unsupported/);
 }
});
test('SouthOutlet source and metadata identity bounds remain explicit',async()=>{
 for(const data of [null,[...items,items[0]],[...items,{name:'bad/name',type:'String'}],[...items,{name:'Unused',type:null}],
  Array.from({length:4097},(_,i)=>({name:'I'+i,type:'String'}))])await assert.rejects(()=>review(source,data),/Unsupported/);
 await assert.rejects(()=>review('x'.repeat(524289)),/Unsupported/);
});
test('SouthOutlet review executes no controller and grants no physical or loaded-host authority',async()=>{
 globalThis.southOutletReviewExecuted=false;
 await assert.rejects(()=>review('globalThis.southOutletReviewExecuted=true;'+source),/Unsupported/);
 assert.equal(globalThis.southOutletReviewExecuted,false);delete globalThis.southOutletReviewExecuted;
 const r=await review();for(const key of ['targetCodeExecuted','commandsSent','intrinsicRuntimeQualified',
  'executionEligibilityQualified','physicalActionQualified','retirementAuthorized'])assert.equal(r[key],false);
});
