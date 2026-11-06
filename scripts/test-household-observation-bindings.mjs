import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {analyzeItemBindings} from './household-consumer-bindings.mjs';
const sch=await readFile(new URL('../tests/fixtures/consumer-sources/schneider-safety-installed-source.txt',import.meta.url),'utf8');
const battery=await readFile(new URL('../openhab/file-config/automation/js/battery-icon.js',import.meta.url),'utf8');
const canary=prefix=>`const {items}=require('openhab'); for (const name of ['Count','Journal','Fault']) items.getItem('${prefix}'+name).persistence.persist('jdbc');`;
const sources=[['hex_schneider_safety',sch],['lightning_goats_held_canary_bootstrap',canary('LightningGoatsHeldCanary')],
 ['lightning_goats_held_canary2_bootstrap',canary('LightningGoatsHeldCanary2')],['/etc/openhab/automation/js/battery-icon.js',battery]];
const numeric=['DCData_Native_Voltage_Raw_cV','DCData_Native_Current_Raw_cA','DCData_Native_Power_Raw_W',
 'MPPT60_Native_PV_Voltage_mV','MPPT60_Native_PV_Current_mA','MPPT60_Native_PV_Power_W','MPPT60_Native_ChargerStatusCode'];
const timestamps=['Schneider_DCData_LastUpdate','Schneider_MPPT60_Fast_LastUpdate','Schneider_ChargerStatus_LastUpdate','Schneider_ACLoad_LastUpdate'];
const types={...Object.fromEntries(numeric.map(name=>[name,'Number'])),...Object.fromEntries(timestamps.map(name=>[name,'DateTime'])),
 MPPT60_PV_Power:'Number:Power',ConextGateway_ACPowerValue:'Number:Power',ChargerStatus:'String',
 SchneiderChargeState:'String',SchneiderTelemetry_Status:'String',BMS_SOC:'Number',DCData_Current:'Number:ElectricCurrent',BatteryIcon:'String',BatteryChargingStatus:'Switch'};
for(const prefix of ['LightningGoatsHeldCanary','LightningGoatsHeldCanary2'])for(const [suffix,type] of [['Count','Number'],['Journal','String'],['Fault','Switch']])types[prefix+suffix]=type;
const items=Object.entries(types).map(([name,type])=>({name,type}));
const review=async([sourceId,source],data=items)=>(await import('./household-observation-bindings.mjs')).reviewObservationBindings(source,{sourceId,items:data});

test('Schneider state helper has thirteen complete input/status/clock targets',async()=>{
 const r=await review(sources[0]);assert.equal(r.unresolved.length,0);
 const state=r.operations.filter(x=>x.line===40&&x.operation==='state_read');assert.equal(state.length,13);
 for(const name of [...timestamps,'DCData_Native_Voltage_Raw_cV','ChargerStatus','SchneiderChargeState','SchneiderTelemetry_Status'])assert(state.some(x=>x.item===name));
 assert(!r.operations.some(x=>x.operation==='sendCommand'));
});
test('Schneider event tables remain separate from current state reads',async()=>{
 const r=await review(sources[0]);assert.equal(r.eventInputs.length,4);
 assert.equal(r.eventInputs.reduce((n,x)=>n+x.items.length,0),10);
 assert.deepEqual(r.eventInputs.map(x=>x.timestampItem),timestamps);
 assert(!r.operations.some(x=>x.operation==='state_read'&&x.item==='DCData_Native_Power_Raw_W'));
});
test('each canary loop keeps three literal targets and explicit nonexecuted JDBC calls',async()=>{
 for(const entry of sources.slice(1,3)){
  const r=await review(entry);assert.equal(r.operations.length,3);assert.equal(r.unresolved.length,0);
  assert.deepEqual(r.operations.map(x=>x.item),r.targets.map(x=>x.item));
  assert.equal(r.persistenceReferences.length,3);assert(r.persistenceReferences.every(x=>x.service==='jdbc'));
  assert(!r.operations.some(x=>['postUpdate','sendCommand'].includes(x.operation)));
 }
});
test('battery redeclarations retain one String target and restore both omitted state reads',async()=>{
 const r=await review(sources[3]);assert.equal(r.unresolved.length,0);
 for(const line of [92,142])assert.deepEqual(r.operations.filter(x=>x.line===line&&x.operation==='postUpdate').map(x=>x.item),['BatteryIcon']);
 for(const line of [90,140])assert(r.operations.some(x=>x.line===line&&x.operation==='state_read'&&x.item==='BatteryIcon'));
 assert.equal(r.registrationLiteralId,'UpdateBatteryIcon');assert.equal(r.loadedRegistrationQualified,false);
});
test('observation reviews preserve ordinary operations and every dependency record',async()=>{
 for(const entry of sources){
  const ordinary=analyzeItemBindings(entry[1],{itemNames:items.map(x=>x.name)}),r=await review(entry);
  assert.deepEqual(r.operations.slice(0,ordinary.operations.length),ordinary.operations);
  for(const field of ['moduleReferences','hostReferences','loaderProbes','unresolvedModuleReferences','inactiveOperations'])assert.deepEqual(r[field],ordinary[field]);
 }
});
test('source identity and namespace evidence cannot transfer across definitions',async()=>{
 await assert.rejects(()=>review([sources[1][0],sources[2][1]]),/Unsupported/);
 for(const sourceId of ['UpdateBatteryIcon','unknown','__proto__',null])await assert.rejects(()=>review([sourceId,battery]),/Unsupported/);
 for(const entry of sources)await assert.rejects(()=>review([entry[0],entry[1]+'\n']),/Unsupported/);
});
test('changed timestamps current thresholds targets or persistence backend require a new review',async()=>{
 for(const [entry,a,b] of [[sources[0],'STAMP_MIN_INTERVAL_SECONDS = 10','STAMP_MIN_INTERVAL_SECONDS = 0'],
  [sources[3],'current > 2.5','current > 0'],[sources[3],'"BatteryIcon"','"OtherIcon"'],
  [sources[1],"persist('jdbc')","persist('other')"],[sources[2],"'Fault'","'Other'"]])
  await assert.rejects(()=>review([entry[0],entry[1].replaceAll(a,b)]),/Unsupported/);
});
test('every reviewed declaration retains its actual type and dimensional contract',async()=>{
 for(const entry of sources){
  const r=await review(entry);
  for(const target of r.targets){
   await assert.rejects(()=>review(entry,items.filter(x=>x.name!==target.item)),/Unsupported/);
   await assert.rejects(()=>review(entry,items.map(x=>x.name===target.item?{...x,type:'Contact'}:x)),/Unsupported/);
  }
 }
});
test('observation source and metadata bounds remain explicit',async()=>{
 for(const data of [null,[...items,items[0]],[...items,{name:'bad/name',type:'String'}],[...items,{name:'Unused',type:null}],
  Array.from({length:4097},(_,i)=>({name:'I'+i,type:'String'}))])await assert.rejects(()=>review(sources[0],data),/Unsupported/);
 await assert.rejects(()=>review([sources[0][0],'x'.repeat(524289)]),/Unsupported/);
});
test('observation review executes no rule, registration, update or persistence call',async()=>{
 globalThis.observationReviewExecuted=false;
 for(const entry of sources){
  await assert.rejects(()=>review([entry[0],'globalThis.observationReviewExecuted=true;'+entry[1]]),/Unsupported/);
  const r=await review(entry);for(const key of ['targetCodeExecuted','commandsSent','itemUpdatesSent',
   'persistenceExecuted','intrinsicRuntimeQualified','executionEligibilityQualified','retirementAuthorized'])assert.equal(r[key],false);
 }
 assert.equal(globalThis.observationReviewExecuted,false);delete globalThis.observationReviewExecuted;
});
