import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const source=await readFile(new URL('../openhab/rules/living-room-circadian.js',import.meta.url),'utf8');
const switches=['living_room_1_Switch','living_room_2_Switch','LED_living_room_1_Switch'];
const actual=['LivingRoomCircadian_LivingRoom1_ActualK','LivingRoomCircadian_LivingRoom2_ActualK','LivingRoomCircadian_LivingRoom3_ActualK'];
const posts=[...actual,'LivingRoomCircadian_TargetK','LivingRoomCircadian_LastResult'];
const items=[...switches.map(name=>({name,type:'Switch'})),...actual.map(name=>({name,type:'Number'})),
 {name:'LivingRoomCircadian_TargetK',type:'Number'},{name:'LivingRoomCircadian_LastResult',type:'String'},
 {name:'LivingRoomCircadian_Enable',type:'Switch'},{name:'Sun_Circadian_Temperature',type:'Number:Temperature'}];
const review=async(text=source,metadata=items)=>(await import('./household-circadian-bindings.mjs')).reviewCircadianBindings(text,{items:metadata});

test('exact reviewed circadian source closes all recognized Item groups',async()=>{
 const r=await review();assert.equal(r.unresolved.length,0);
 for(const line of [80,107,132,136])for(const operation of ['lookup','state_read'])
  assert.deepEqual(r.operations.filter(x=>x.line===line&&x.operation===operation).map(x=>x.item),switches);
 for(const [line,operation] of [[22,'lookup'],[23,'state_read'],[23,'postUpdate']])
  assert.deepEqual(r.operations.filter(x=>x.line===line&&x.operation===operation).map(x=>x.item),posts);
 assert(r.operations.every(x=>x.installed));assert.equal(r.targetCodeExecuted,false);
});

test('circadian review preserves correlated bulb identity and typed diagnostic targets',async()=>{
 const r=await review();assert.equal(r.bulbs.length,3);
 r.bulbs.forEach((b,i)=>{assert.equal(b.switchItem,switches[i]);assert.equal(b.actualItem,actual[i]);});
 for(const op of r.operations.filter(x=>x.resolution==='exact_reviewed_circadian_source')){
  assert.equal(op.bindings[0].reviewedSourceSha256,r.sourceSha256);
  if(switches.includes(op.item))assert.equal(op.bindings[0].bulbUID,r.bulbs[switches.indexOf(op.item)].uid);
 }
});

test('circadian raw device requests remain explicit outside the Item operation inventory',async()=>{
 const r=await review();assert.equal(r.deviceActions.service,'smartlife.iot.smartbulb.lightingservice');
 assert.deepEqual(r.deviceActions.methods,['get_light_state','transition_light_state']);
 assert.equal(r.deviceActions.targetThingUIDs.length,3);
 assert.equal(r.deviceActions.executed,false);assert.equal(r.physicalActionQualified,false);
 assert.equal(r.executionEligibilityQualified,false);assert.equal(r.retirementAuthorized,false);
});

test('circadian review refuses altered commands policy freshness and callbacks',async()=>{
 for(const [a,b] of [["'transition_light_state'","'set_light_state'"],['const TARGET_MAX_AGE_MS = 120000','const TARGET_MAX_AGE_MS = 120001'],
  ["if (!enabled()) { disabled(); return; }","if (enabled()) { disabled(); return; }"],['post(b.actualItem,','post(b.switchItem,']])
  await assert.rejects(()=>review(source.replace(a,b)),/Unsupported/);
});

test('circadian review refuses changed table targets or hardware identities',async()=>{
 for(const [a,b] of [[switches[0],'OtherSwitch'],[actual[0],'OtherActual'],['tplinksmarthome:kl125:E7FA31','tplinksmarthome:kl125:OTHER']])
  await assert.rejects(()=>review(source.replaceAll(a,b)),/Unsupported/);
});

test('circadian review is explicitly bound to bytes including comments',async()=>{
 await assert.rejects(()=>review(source+'\n'),/Unsupported/);
 await assert.rejects(()=>review('// newer source\n'+source),/Unsupported/);
});

test('circadian review refuses missing or differently typed Item declarations',async()=>{
 for(const required of items){
  await assert.rejects(()=>review(source,items.filter(x=>x.name!==required.name)),/Unsupported/);
  await assert.rejects(()=>review(source,items.map(x=>x===required?{...x,type:'Contact'}:x)),/Unsupported/);
 }
});

test('circadian review bounds and validates the entire metadata identity list',async()=>{
 for(const metadata of [null,[...items,items[0]],[...items,{name:'bad/name',type:'Switch'}],
  [...items,{name:'Unused',type:42}],Array.from({length:4097},(_,i)=>({name:'I'+i,type:'String'}))])
  await assert.rejects(()=>review(source,metadata),/Unsupported/);
 await assert.rejects(()=>review('x'.repeat(524289)),/Unsupported/);
});

test('circadian review never evaluates supplied source',async()=>{
 globalThis.circadianReviewExecution=false;
 await assert.rejects(()=>review('globalThis.circadianReviewExecution=true;'+source),/Unsupported/);
 assert.equal(globalThis.circadianReviewExecution,false);delete globalThis.circadianReviewExecution;
});
