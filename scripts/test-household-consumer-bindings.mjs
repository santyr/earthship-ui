import test from 'node:test';
import assert from 'node:assert/strict';
const analyze=async source=>(await import('./household-consumer-bindings.mjs')).analyzeItemBindings(source,{itemNames:['A','B','C','Outer','Inner','BMS_SOC']});
const targets=result=>[...new Set(result.operations.map(x=>x.item))].sort();

test('empty closed records retain inactive operations separately from target bindings',async()=>{
 const r=await analyze(`const P={};for(const [id,policy] of Object.entries(P)){items.getItem(id).state;items.getItem('A').postUpdate('OFF');}`);
 assert.deepEqual(r.operations,[]);assert.deepEqual(r.unresolved,[]);
 assert.equal(r.inactiveOperations.length,4);
 for(const x of r.inactiveOperations){
  assert.equal(x.proof.reason,'closed_empty_record_iteration');
  assert.equal(x.proof.recordName,'P');assert.equal(x.proof.iteration,'entries');
  assert.equal(x.proof.intrinsicRuntimeQualified,false);assert(!('item' in x));
 }
 assert.equal(r.targetCodeExecuted,false);
});

test('empty values loops distinguish body operations from header and following operations',async()=>{
 const r=await analyze(`const P={};for(const id of Object.values(P)){items.getItem(id);}items.getItem('A');`);
 assert.deepEqual(targets(r),['A']);assert.equal(r.inactiveOperations.length,1);
 const header=await analyze(`const P={};for(const id of (items.getItem('B'),Object.values(P))){items.getItem(id);}`);
 assert.deepEqual(targets(header),['B']);assert.equal(header.inactiveOperations.length,0);assert(header.unresolved.length);
});

test('empty record proofs refuse mutation escapes exports and dynamic evaluation',async()=>{
 for(const setup of [`const P={};P.x='A';`,`const P={};use(P);`,`export const P={};`,
  `let P={};`,`var P={};`,`const P={};eval('change');`,`const P={};Object.assign(P,{x:'A'});`]){
  const r=await analyze(setup+`for(const id of Object.values(P)){items.getItem(id);}`);
  assert.equal(r.inactiveOperations.length,0);assert.equal(r.unresolved.length,1);
 }
});

test('empty record proofs refuse changed or shadowed intrinsic enumerators',async()=>{
 for(const setup of [`const Object=custom;`,`Object.values=custom;`,`const O=Object;`,
  `globalThis.Object=custom;`,`Array.prototype[Symbol.iterator]=custom;`,`const f=Object.values;`]){
  const r=await analyze(setup+`const P={};for(const id of Object.values(P)){items.getItem(id);}`);
  assert.equal(r.inactiveOperations.length,0);assert.equal(r.unresolved.length,1);
 }
});

test('empty record proofs do not cross deferred function bodies',async()=>{
 const r=await analyze(`const P={};for(const id of Object.values(P)){items.getItem(id);var f=()=>items.getItem(unknown);}f();`);
 assert.equal(r.inactiveOperations.length,1);assert.equal(r.unresolved.length,1);
 const nested=await analyze(`const P={};const callback=()=>{for(const id of Object.values(P)){items.getItem(id);}};register(callback);`);
 assert.equal(nested.inactiveOperations.length,1);assert.equal(nested.unresolved.length,0);
});

test('empty record proofs require supported synchronous loop and initialized binding shapes',async()=>{
 for(const source of [
  `const P={};for await(const id of Object.values(P)){items.getItem(id);}`,
  `const P={};for(let id of Object.values(P)){items.getItem(id);}`,
  `const P={};for(const [id,...rest] of Object.entries(P)){items.getItem(id);}`,
  `for(const id of Object.values(P)){items.getItem(id);}const P={};`,
  `const P={};for(const id of Object.values?.(P)){items.getItem(id);}`,
  `const P={...other};for(const id of Object.values(P)){items.getItem(id);}`]){
  const r=await analyze(source);assert.equal(r.inactiveOperations.length,0);assert.equal(r.unresolved.length,1);
 }
});

test('empty record proofs follow lexical identity and preserve nonempty sibling targets',async()=>{
 const r=await analyze(`const P={a:'A'};for(const id of Object.values(P)){items.getItem(id);}{const P={};for(const id of Object.values(P)){items.getItem(id);}}`);
 assert.deepEqual(targets(r),['A']);assert.equal(r.inactiveOperations.length,1);assert.equal(r.unresolved.length,0);
});

test('empty record proofs do not suppress independently callable nested declarations',async()=>{
 const r=await analyze(`const P={};for(const id of Object.values(P)){function read(name){items.getItem(name);}}read('A');`);
 assert.equal(r.inactiveOperations.length,0);assert(r.unresolved.length);
});

test('comments and payload strings are not operation targets',async()=>{
 const r=await analyze(`// items.getItem('Ignored')\nitems.getItem('A').state; events.postUpdate('B','Payload'); items.getItem('C').sendCommand('ON');`);
 assert.deepEqual(targets(r),['A','B','C']);assert.equal(r.unresolved.length,0);
 assert.equal(r.operations.find(x=>x.operation==='sendCommand').item,'C');
});
test('immutable lexical strings resolve with a binding proof',async()=>{
 const r=await analyze(`const ITEM='A'; items.getItem(ITEM).state;`);
 assert.deepEqual(targets(r),['A']);assert.equal(r.unresolved.length,0);
 assert.equal(r.operations[0].resolution,'lexical_const');assert.equal(r.operations[0].bindings[0].name,'ITEM');
});
test('string concatenation and templates use only immutable primitives',async()=>{
 const r=await analyze("const P='BMS_';const I=P+'SOC';items.getItem(I);items.getItem(`${P}SOC`);");
 assert.deepEqual(targets(r),['BMS_SOC']);assert.equal(r.unresolved.length,0);
});
test('block shadowing resolves to each own declaration',async()=>{
 const r=await analyze(`const ITEM='Outer';{const ITEM='Inner';items.getItem(ITEM);}items.getItem(ITEM);`);
 assert.deepEqual(targets(r),['Inner','Outer']);assert.equal(r.unresolved.length,0);
});
test('function parameters shadow outer constants',async()=>{
 const r=await analyze(`const ITEM='Outer';function f(ITEM){items.getItem(ITEM);}items.getItem(ITEM);`);
 assert.deepEqual(targets(r),['Outer']);assert.equal(r.unresolved.length,1);
});
test('destructured parameters shadow outer constants',async()=>{
 const r=await analyze(`const ITEM='Outer';const f=({ITEM})=>items.getItem(ITEM);`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
});
test('var hoisting inside a nested block cannot expose an outer constant',async()=>{
 const r=await analyze(`const ITEM='Outer';function f(){items.getItem(ITEM);if(ok){var ITEM='Inner';}}`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
});
test('mutable lets and vars remain unknown even with a string initializer',async()=>{
 const r=await analyze(`let A='A';var B='B';items.getItem(A);items.getItem(B);`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,2);
});
test('constant objects and properties are not assumed immutable',async()=>{
 const r=await analyze(`const CFG={item:'A'};CFG.item='B';items.getItem(CFG.item);`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
});
test('catch parameters shadow outer constants',async()=>{
 const r=await analyze(`const ITEM='Outer';try{}catch(ITEM){items.getItem(ITEM);}items.getItem(ITEM);`);
 assert.deepEqual(targets(r),['Outer']);assert.equal(r.unresolved.length,1);
});
test('loop bindings and imports remain unknown',async()=>{
 const r=await analyze(`import ITEM from 'unknown';for(const ITEM of values){items.getItem(ITEM);}items.getItem(ITEM);`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,2);
});
test('named class expressions shadow outer constants',async()=>{
 const r=await analyze(`const ITEM='Outer';const C=class ITEM{f(){return items.getItem(ITEM);}};items.getItem(ITEM);`);
 assert.deepEqual(targets(r),['Outer']);assert.equal(r.unresolved.length,1);
});
test('cyclic and computed constants remain bounded and unresolved',async()=>{
 const r=await analyze(`const A=B;const B=A;const C=compute();items.getItem(A);items.getItem(C);`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,2);
});
test('different source analyses never share bindings',async()=>{
 await analyze(`const ITEM='A';items.getItem(ITEM);`);const r=await analyze(`items.getItem(ITEM);`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
});
test('missing literal targets remain explicit rather than being discarded',async()=>{
 const r=await analyze(`const ITEM='Missing';items.getItem(ITEM);`);
 assert.equal(r.operations[0].item,'Missing');assert.equal(r.operations[0].installed,false);
});
test('target code and calls are never evaluated',async()=>{
 const r=await analyze(`throw new Error('must not execute');const ITEM=globalThis.exfiltrate();items.getItem(ITEM);`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
});
test('malformed source and unbounded inputs are refused',async()=>{
 const {analyzeItemBindings:f}=await import('./household-consumer-bindings.mjs');
 assert.throws(()=>f('const =',{itemNames:[]}));assert.throws(()=>f('x'.repeat(524289),{itemNames:[]}));
 assert.throws(()=>f('',{itemNames:Array(4097).fill('A')}));
});
test('expanding aliases cannot manufacture unbounded Item target strings',async()=>{
 const declarations=["const A0='A';",...Array.from({length:30},(_,i)=>`const A${i+1}=A${i}+A${i};`)];
 const r=await analyze(declarations.join('')+'items.getItem(A30);');
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
});
test('Item receiver aliases retain target and declaration proofs',async()=>{
 const r=await analyze(`const NAME='A';const item=items.getItem(NAME);const alias=item;alias.postUpdate('B');alias.sendCommand('ON');alias.numericState;`);
 assert.equal(r.unresolved.length,0);
 for(const operation of ['postUpdate','sendCommand','state_read']){
  const proof=r.operations.find(x=>x.operation===operation);
  assert.equal(proof.item,'A');assert.deepEqual(proof.bindings.map(x=>x.name),['alias','item','NAME']);
  assert.equal(proof.bindings[0].role,'item_receiver');
 }
});
test('receiver alias scope follows the declaration rather than the use site',async()=>{
 const r=await analyze(`const NAME='Outer';const item=items.getItem(NAME);{const NAME='Inner';item.postUpdate('ON');}`);
 assert.equal(r.operations.find(x=>x.operation==='postUpdate').item,'Outer');
});
test('receiver parameters, mutable aliases and properties remain unresolved',async()=>{
 const r=await analyze(`const item=items.getItem('A');function f(item){item.sendCommand('ON');}let mutable=item;mutable.postUpdate('B');const box={item};box.item.postUpdate('C');`);
 assert.equal(r.unresolved.length,3);
 assert.equal(r.operations.filter(x=>['postUpdate','sendCommand'].includes(x.operation)).length,0);
});
test('receiver cycles and unknown factory calls remain unresolved',async()=>{
 const r=await analyze(`const a=b;const b=a;const c=factory();a.postUpdate('A');c.sendCommand('B');`);
 assert.equal(r.unresolved.length,2);
 assert.deepEqual(targets(r),[]);
});
test('string aliases cannot masquerade as Item receivers',async()=>{
 const r=await analyze(`const item='A';item.postUpdate('B');item.sendCommand('C');`);
 assert.equal(r.unresolved.length,2);assert.deepEqual(targets(r),[]);
});
test('long receiver alias chains are bounded',async()=>{
 const source=["const a0=items.getItem('A');",...Array.from({length:40},(_,i)=>`const a${i+1}=a${i};`),'a40.postUpdate("B");'].join('');
 const r=await analyze(source);assert.equal(r.unresolved.length,1);
});
test('closed local helper targets include every literal caller with proof',async()=>{
 const r=await analyze(`function read(name){return items.getItem(name).state;}read('A');read('B');`);
 assert.deepEqual(targets(r),['A','B']);assert.equal(r.unresolved.length,0);
 const proof=r.operations.find(x=>x.operation==='lookup');
 assert.equal(proof.resolution,'closed_helper_calls');
 assert.equal(proof.bindings[0].functionName,'read');assert.equal(proof.bindings[0].callLine,1);
});
test('one unknown caller prevents a false complete helper target set',async()=>{
 const r=await analyze(`function read(name){items.getItem(name);}read('A');read(event.itemName);`);
 assert.equal(r.unresolved.length,1);assert.deepEqual(targets(r),[]);
});
test('escaped and reassigned functions cannot establish closed calls',async()=>{
 for(const escape of ['register(read);',"read.call(null,'B');",'globalThis.read=read;',"read=other;",'const alias=read;']){
  const r=await analyze(`function read(name){items.getItem(name);}read('A');${escape}`);
  assert.equal(r.unresolved.length,1);assert.deepEqual(targets(r),[]);
 }
});
test('parameter mutation including closure and destructuring stays unknown',async()=>{
 for(const mutation of ["name='B';","[name]=['B'];","function change(){name='B';}change();",'name++;']){
  const r=await analyze(`function read(name){${mutation}items.getItem(name);}read('A');`);
  assert.equal(r.unresolved.length,1);assert.deepEqual(targets(r),[]);
 }
});
test('lexical helper shadowing does not collect unrelated calls',async()=>{
 const r=await analyze(`function read(name){items.getItem(name);}read('Outer');function wrapper(){function read(name){items.getItem(name);}read('Inner');}wrapper();`);
 assert.deepEqual(targets(r),['Inner','Outer']);assert.equal(r.unresolved.length,0);
});
test('parameter chains retain original call-site string correlation',async()=>{
 const r=await analyze(`function read(a,b){items.getItem(a+b);}function outer(x,y){read(x,y);}outer('A','');outer('','B');`);
 assert.deepEqual(targets(r),['A','B']);assert.equal(r.unresolved.length,0);
 assert.equal(r.operations.filter(x=>x.operation==='lookup').length,2);
});
test('helper Item receivers preserve parameter target proofs',async()=>{
 const r=await analyze(`function post(name,value){const item=items.getItem(name);item.postUpdate(value);}post('A','B');`);
 assert.equal(r.unresolved.length,0);assert.equal(r.operations.find(x=>x.operation==='postUpdate').item,'A');
});
test('recursive, exported, dynamic-scope and optional helper calls stay unresolved',async()=>{
 for(const source of [
  `function read(name){items.getItem(name);read(name);}read('A');`,
  `export function read(name){items.getItem(name);}read('A');`,
  `function read(name){items.getItem(name);}eval('unknown');read('A');`,
  `function read(name){items.getItem(name);}globalThis.eval('unknown');read('A');`,
  `function read(name){items.getItem(name);}read?.('A');`,
  `function read(name){items.getItem(name);arguments[0]='B';}read('A');`]){
  const r=await analyze(source);assert.equal(r.unresolved.length,1);assert.deepEqual(targets(r),[]);
 }
});
test('sloppy block function rebinding cannot masquerade as a closed helper',async()=>{
 const r=await analyze(`function read(name){items.getItem(name);}read('A');{function read(name){items.getItem(name);}read('B');}read(event.itemName);`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,2);
});
test('repeated resolution work has a finite analysis budget',async()=>{
 const {analyzeItemBindings:f}=await import('./household-consumer-bindings.mjs');
 // This source is within the wire/AST bounds. Increase repeated helper work
 // instead of relying on a wall-clock timeout to terminate analysis.
 const heavy=`function read(name){${'items.getItem(name);'.repeat(3200)}}`+"read('A');".repeat(64);
 assert(heavy.length<524288);
 assert.throws(()=>f(heavy,{itemNames:['A']}),/Bounded binding resolution/);
});
test('unbounded call alternatives and omitted parameters stay unresolved',async()=>{
 for(const calls of ["read();",Array.from({length:65},()=>"read('A');").join('')]){
  const r=await analyze(`function read(name){items.getItem(name);}${calls}`);
  assert.equal(r.unresolved.length,1);assert.deepEqual(targets(r),[]);
 }
});
test('spread arguments cannot shift a later helper parameter into a false target proof',async()=>{
 for(const prefix of ['...event.args',"...['A','B']"]){
  const r=await analyze(`function read(ignored,name){items.getItem(name);}read(${prefix},'Wrong');`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});
test('one spread caller prevents a false closed set from other literal callers',async()=>{
 const r=await analyze(`function read(ignored,name){items.getItem(name);}read('','A');read(...event.args,'B');`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
});
test('closed scalar record properties retain key and declaration proofs',async()=>{
 const r=await analyze(`const CFG={item:'A',enabled:true,limit:5};if(CFG.enabled)items.getItem(CFG.item).state;`);
 assert.deepEqual(targets(r),['A']);assert.equal(r.unresolved.length,0);
 const proof=r.operations.find(x=>x.operation==='lookup');
 assert.equal(proof.resolution,'closed_record_property');assert.equal(proof.bindings[0].name,'CFG');
 assert.equal(proof.bindings[0].property,'item');assert.equal(proof.bindings[0].role,'closed_record_property');
});
test('closed record properties support scalar aliases templates and Item receivers',async()=>{
 const r=await analyze("const PREFIX='BMS_';const CFG={name:`${PREFIX}SOC`};const I=CFG['name'];const item=items.getItem(I);item.postUpdate('B');");
 assert.deepEqual(targets(r),['BMS_SOC']);assert.equal(r.unresolved.length,0);
 assert(r.operations.find(x=>x.operation==='postUpdate').bindings.some(x=>x.property==='name'));
});
test('closed record declarations retain lexical shadowing',async()=>{
 const r=await analyze(`const CFG={item:'Outer'};{const CFG={item:'Inner'};items.getItem(CFG.item);}items.getItem(CFG.item);`);
 assert.deepEqual(targets(r),['Inner','Outer']);assert.equal(r.unresolved.length,0);
});
test('closed helper parameters in scalar record values preserve caller correlation',async()=>{
 const r=await analyze(`function read(a,b){const CFG={a,b};items.getItem(CFG.a+CFG.b);}read('A','');read('','B');`);
 assert.deepEqual(targets(r),['A','B']);assert.equal(r.unresolved.length,0);
 assert.equal(r.operations.filter(x=>x.operation==='lookup').length,2);
});
test('every record mutation form prevents a closed property proof',async()=>{
 for(const mutation of ["CFG.item='B';",'CFG.item++;',"delete CFG.item;","[CFG.item]=['B'];",'for(CFG.item of values){}',"Object.assign(CFG,{item:'B'});"]){
  const r=await analyze(`const CFG={item:'A'};${mutation}items.getItem(CFG.item);`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});
test('record aliases exports and escapes cannot become closed proofs',async()=>{
 for(const escape of ['const alias=CFG;', 'register(CFG);','globalThis.cfg=CFG;','JSON.stringify(CFG);','const box={CFG};','const copy={...CFG};','export {CFG};']){
  const r=await analyze(`const CFG={item:'A'};${escape}items.getItem(CFG.item);`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
 const exported=await analyze(`export const CFG={item:'A'};items.getItem(CFG.item);`);
 assert.deepEqual(targets(exported),[]);assert.equal(exported.unresolved.length,1);
});
test('record method calls including tags cannot expose a mutable receiver',async()=>{
 for(const call of ['CFG.item();','new CFG.item();','CFG.item`text`;']){
  const r=await analyze(`const CFG={item:'A'};${call}items.getItem(CFG.item);`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});
test('dynamic and inherited property reads do not qualify an otherwise literal record',async()=>{
 for(const read of ['CFG[event.key];','CFG.toString;','CFG.__proto__;']){
  const r=await analyze(`const CFG={item:'A'};${read}items.getItem(CFG.item);`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});
test('unsupported record shapes and duplicate or prototype keys remain unresolved',async()=>{
 for(const record of ["{get item(){return 'A'}}","{item(){return 'A'}}","{...other,item:'A'}","{[key]:'A'}","{item:'A',item:'B'}","{__proto__:'A',item:'A'}","{item:'A',nested:{}}","factory()"]){
  const r=await analyze(`const CFG=${record};items.getItem(CFG.item);`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});
test('mutable record bindings and property aliases stay unresolved',async()=>{
 for(const declaration of ["let CFG={item:'A'};","var CFG={item:'A'};","const box={item:'A'};const CFG=box;"]){
  const r=await analyze(declaration+'items.getItem(CFG.item);');
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});
test('record cycles unknown scalar values and oversize records stay unresolved',async()=>{
 for(const source of ["const CFG={item:CFG.item};","const CFG={item:event.item};",'const CFG={'+Array.from({length:65},(_,i)=>`k${i}:'A'`).join(',')+'};']){
  const r=await analyze(source+'items.getItem(CFG.item);');
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});
test('dynamic scope prevents closure of mutable object literals',async()=>{
 for(const dynamic of ["eval('unknown');","globalThis.eval('unknown');","Function('unknown');"]){
  const r=await analyze(`const CFG={item:'A'};${dynamic}items.getItem(CFG.item);`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});
test('numeric configuration arithmetic does not hide independent string Item properties',async()=>{
 const r=await analyze(`const CFG={item:'A',gap:60*1000,low:-1,enabled:!false};if(CFG.enabled)items.getItem(CFG.item);`);
 assert.deepEqual(targets(r),['A']);assert.equal(r.unresolved.length,0);
 const numeric=await analyze(`const CFG={item:60*1000};items.getItem(CFG.item);`);
 assert.deepEqual(targets(numeric),[]);assert.equal(numeric.unresolved.length,1);
});
test('closed one-return Item helper proves exact receiver call target',async()=>{
 const r=await analyze(`function item(name){return items.getItem(name);}item('A').postUpdate('B');`);
 assert.equal(r.unresolved.length,0);
 const proof=r.operations.find(x=>x.operation==='postUpdate');assert.equal(proof.item,'A');
 assert(proof.bindings.some(x=>x.role==='closed_helper_item_return'&&x.functionName==='item'));
});
test('helper receiver returns preserve caller identity instead of mixing other calls',async()=>{
 const r=await analyze(`function item(name){return items.getItem(name);}
 item('A').postUpdate('x');
 item('B').sendCommand('OFF');`);
 assert.equal(r.unresolved.length,0);
 assert.deepEqual(r.operations.filter(x=>x.operation==='postUpdate').map(x=>x.item),['A']);
 assert.deepEqual(r.operations.filter(x=>x.operation==='sendCommand').map(x=>x.item),['B']);
});
test('immutable aliases of helper-returned Items retain exact proofs',async()=>{
 const r=await analyze(`function item(name){return items.getItem(name);}const a=item('A');const alias=a;alias.numericState;alias.postUpdate('x');`);
 assert.equal(r.unresolved.length,0);
 assert.equal(r.operations.find(x=>x.operation==='postUpdate').item,'A');
 assert.deepEqual(r.operations.find(x=>x.operation==='postUpdate').bindings.slice(0,2).map(x=>x.name),['alias','a']);
});
test('constant receiver returns and nested wrappers remain typed without invocation',async()=>{
 const r=await analyze(`const target=items.getItem('A');function inner(){return target;}function outer(){return inner();}outer().postUpdate('x');`);
 assert.equal(r.unresolved.length,0);assert.equal(r.operations.find(x=>x.operation==='postUpdate').item,'A');
});
test('cross-helper parameter contexts stay correlated in returned receivers',async()=>{
 const r=await analyze(`function item(name){return items.getItem(name);}function write(name){item(name).postUpdate('x');}write('A');write('B');`);
 assert.equal(r.unresolved.length,0);
 assert.deepEqual(r.operations.filter(x=>x.operation==='postUpdate').map(x=>x.item).sort(),['A','B']);
});
test('returned string scalar is never an Item receiver',async()=>{
 const r=await analyze(`function item(){return 'A';}item().postUpdate('x');`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
});
test('escaped exported or reassigned Item factories remain unknown',async()=>{
 for(const extra of ['register(item);','const alias=item;','item=other;','export {item};']){
  const r=await analyze(`function item(name){return items.getItem(name);}item('A').postUpdate('x');${extra}`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
  assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
 }
});
test('async generator and multi-statement helper returns are not Item proofs',async()=>{
 for(const declaration of [
  `async function item(name){return items.getItem(name);}`,
  `function* item(name){return items.getItem(name);}`,
  `function item(name){sideEffect();return items.getItem(name);}`,
  `function item(name){if(event.ok)return items.getItem(name);return other;}`,
  `function item(name='A'){return items.getItem(name);}`]){
  const r=await analyze(declaration+`item('A').postUpdate('x');`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
  assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
 }
});
test('direct and mutual receiver-return recursion are bounded and refused',async()=>{
 for(const source of [
  `function item(name){return item(name);}item('A').postUpdate('x');`,
  `function item(name){return other(name);}function other(name){return item(name);}item('A').postUpdate('x');`]){
  const r=await analyze(source);assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
  assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
 }
});
test('one unknown or spread factory caller cannot hide behind a known receiver call',async()=>{
 for(const extra of ['item(event.name);',"item(...event.args,'B');"]){
  const r=await analyze(`function item(name){return items.getItem(name);}item('A').postUpdate('x');${extra}`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
  assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
 }
});
test('lexically shadowed API names cannot manufacture native Item receiver proofs',async()=>{
 for(const declaration of ["function getItem(){return 'A';}","const getItem=()=> 'A';"]){
  const r=await analyze(declaration+`getItem('A').postUpdate('x');`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 }
 const wrapped=await analyze(`function postUpdate(name){return items.getItem(name);}postUpdate('A').sendCommand('OFF');`);
 assert.equal(wrapped.operations.filter(x=>x.operation==='postUpdate').length,0);
 assert.equal(wrapped.operations.find(x=>x.operation==='sendCommand').item,'A');
});
test('helper-return state reads retain record and receiver proofs',async()=>{
 const r=await analyze(`const CFG={item:'A'};function item(){return items.getItem(CFG.item);}item().state;`);
 assert.equal(r.unresolved.length,0);const proof=r.operations.find(x=>x.operation==='state_read');
 assert.equal(proof.item,'A');assert(proof.bindings.some(x=>x.role==='closed_helper_item_return'));
 assert(proof.bindings.some(x=>x.role==='closed_record_property'));
});
test('deep typed receiver-return chains retain the existing depth bound',async()=>{
 const source=["function f0(){return items.getItem('A');}",...Array.from({length:40},(_,i)=>`function f${i+1}(){return f${i}();}`),'f40().postUpdate("x");'].join('');
 const r=await analyze(source);assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
});


test('closed helper receiver parameters retain Item identity',async()=>{
 const r=await analyze(`function update(target,value){target.postUpdate(value);}update(items.getItem('A'),'x');`);
 const proof=r.operations.find(x=>x.operation==='postUpdate');assert.equal(proof?.item,'A');
 assert(proof.bindings.some(x=>x.role==='closed_helper_item_parameter'));assert.equal(r.unresolved.length,0);
});
test('Item-return helpers can supply closed receiver parameters with unused defaults',async()=>{
 const r=await analyze(`function item(name){return items.getItem(name);}function update(target,value,extra=false){target.postUpdate(value);}update(item('A'),'x');update(item('B'),'y',true);`);
 assert.deepEqual(r.operations.filter(x=>x.operation==='postUpdate').map(x=>x.item).sort(),['A','B']);
 assert.equal(r.unresolved.length,0);
});
test('immutable aliases of typed helper parameters preserve original proofs',async()=>{
 const r=await analyze(`function write(target){const alias=target;alias.sendCommand('OFF');}write(items.getItem('A'));`);
 const proof=r.operations.find(x=>x.operation==='sendCommand');assert.equal(proof?.item,'A');
 assert(proof.bindings.some(x=>x.name==='alias'));assert(proof.bindings.some(x=>x.role==='closed_helper_item_parameter'));
});
test('typed receiver parameters cross nested closed callers',async()=>{
 const r=await analyze(`function write(target){target.postUpdate('x');}function forward(target){write(target);}forward(items.getItem('A'));forward(items.getItem('B'));`);
 assert.deepEqual(r.operations.filter(x=>x.operation==='postUpdate').map(x=>x.item).sort(),['A','B']);
 assert.equal(r.unresolved.length,0);
});
test('typed parameter returns keep syntactic helper calls correlated',async()=>{
 const r=await analyze(`function item(name){return items.getItem(name);}function retain(target){return target;}retain(item('A')).postUpdate('x');retain(item('B')).sendCommand('OFF');`);
 assert.deepEqual(r.operations.filter(x=>x.operation==='postUpdate').map(x=>x.item),['A']);
 assert.deepEqual(r.operations.filter(x=>x.operation==='sendCommand').map(x=>x.item),['B']);
});
test('strings arbitrary objects and missing receiver arguments never become Items',async()=>{
 for(const argument of ["'A'",'event.target','{}','']){
  const r=await analyze(`function write(target){target.postUpdate('x');}write(${argument});`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
  assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
 }
});
test('one unknown receiver caller prevents partial proof across known callers',async()=>{
 for(const extra of ['write(event.target);','write();',"write(...event.args);"]){
  const r=await analyze(`function write(target){target.postUpdate('x');}write(items.getItem('A'));${extra}`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
  assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
 }
});
test('mutated receiver parameters and default-argument writes stay unknown',async()=>{
 for(const declaration of [
  `function write(target){target=items.getItem('B');target.postUpdate('x');}`,
  `function write(target,extra=(target=items.getItem('B'))){target.postUpdate('x');}`,
  `function write(target){({target}=event);target.postUpdate('x');}`]){
  const r=await analyze(declaration+`write(items.getItem('A'));`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 }
});
test('escaped and recursive receiver-parameter helpers remain unqualified',async()=>{
 for(const source of [
  `function write(target){target.postUpdate('x');}register(write);write(items.getItem('A'));`,
  `function write(target){write(target);target.postUpdate('x');}write(items.getItem('A'));`,
  `function write(target){forward(target);target.postUpdate('x');}function forward(target){write(target);}write(items.getItem('A'));`]){
  const r=await analyze(source);assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 }
});
test('state reads through closed typed receiver parameters retain identity',async()=>{
 const r=await analyze(`function read(target){return target.state;}read(items.getItem('A'));`);
 assert.equal(r.operations.find(x=>x.operation==='state_read')?.item,'A');
});
test('typed receiver parameters preserve the closed-caller count bound',async()=>{
 const source=`function write(target){target.sendCommand('OFF');}`+Array.from({length:65},()=>`write(items.getItem('A'));`).join('');
 const r=await analyze(source);assert.equal(r.operations.filter(x=>x.operation==='sendCommand').length,0);
 assert(r.unresolved.some(x=>x.operation==='dynamic_sendCommand'));
});
test('typed receiver forwarding preserves the depth bound',async()=>{
 const source=[`function f0(target){target.postUpdate('x');}`,...Array.from({length:40},(_,i)=>`function f${i+1}(target){f${i}(target);}`),`f40(items.getItem('A'));`].join('');
 const r=await analyze(source);assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
});


test('single initialized local var Item handles resolve without accepting scalar variables',async()=>{
 for(const kind of ['var','let']){
  const r=await analyze(`function update(){${kind} target=items.getItem('A');target.postUpdate('x');target.state;}update();`);
  const proof=r.operations.find(x=>x.operation==='postUpdate');assert.equal(proof?.item,'A');
  assert(proof.bindings.some(x=>x.role==='closed_local_item_receiver'&&x.declarationKind===kind));
  assert.equal(r.operations.find(x=>x.operation==='state_read')?.item,'A');assert.equal(r.unresolved.length,0);
 }
 const scalar=await analyze(`function update(){var name='A';items.getItem(name);}update();`);
 assert.equal(scalar.operations.filter(x=>x.operation==='lookup').length,0);
});
test('local receiver proofs work in callback functions and nested lexical blocks',async()=>{
 const r=await analyze(`register(()=>{try{var target=items.getItem('A');if(ok){target.postUpdate('x');}}catch(error){}});`);
 assert.equal(r.operations.find(x=>x.operation==='postUpdate')?.item,'A');
});
test('local receiver alias chains and closed helper targets preserve caller identity',async()=>{
 const r=await analyze(`function item(name){return items.getItem(name);}function update(name){var target=item(name);let alias=target;alias.sendCommand('OFF');}update('A');update('B');`);
 assert.deepEqual(r.operations.filter(x=>x.operation==='sendCommand').map(x=>x.item).sort(),['A','B']);
 assert.equal(r.unresolved.length,0);
});
test('mutable scalar and global Item variables stay unqualified',async()=>{
 for(const source of [
  `var target=items.getItem('A');target.postUpdate('x');`,
  `let target=items.getItem('A');target.postUpdate('x');`,
  `function update(){var target='A';events.postUpdate(target,'x');}update();`]){
  const r=await analyze(source);assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 }
});
test('any local receiver write invalidates its whole alias proof',async()=>{
 for(const write of ["target=items.getItem('B');","target++;","({target}=event);","for(target of event.values){}"]){
  const r=await analyze(`function update(){var target=items.getItem('A');target.postUpdate('x');${write}}update();`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 }
});
test('duplicate var declarations and parameter collisions cannot prove local aliases',async()=>{
 for(const source of [
  `function update(){var target=items.getItem('A');target.postUpdate('x');var target;}`,
  `function update(){var target=items.getItem('A');var target=items.getItem('B');target.postUpdate('x');}`,
  `function update(target){var target=items.getItem('A');target.postUpdate('x');}`]){
  const r=await analyze(source+`update();`);assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 }
});
test('uses before local initialization or outside its declaration block remain unknown',async()=>{
 for(const body of [
  `target.postUpdate('x');var target=items.getItem('A');`,
  `if(ok){var target=items.getItem('A');}target.postUpdate('x');`,
  `var target=items.getItem(target);target.postUpdate('x');`]){
  const r=await analyze(`function update(){${body}}update();`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 }
});
test('locals captured by another function do not qualify receiver flow',async()=>{
 const r=await analyze(`function update(){var target=items.getItem('A');register(()=>target.postUpdate('x'));}update();`);
 assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
});
test('loop-created mutable local aliases stay unknown',async()=>{
 for(const body of [
  `for(let i=0;i<2;i++){var target=items.getItem('A');target.postUpdate('x');}`,
  `while(ok){let target=items.getItem('A');target.postUpdate('x');}`,
  `do{var target=items.getItem('A');target.postUpdate('x');}while(ok);`]){
  const r=await analyze(`function update(){${body}}update();`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 }
});
test('dynamic scope and static-block var scopes cannot qualify local receivers',async()=>{
 for(const body of [`var target=items.getItem('A');eval(event.code);target.postUpdate('x');`,`var target=items.getItem('A');arguments[0]=event.target;target.postUpdate('x');`]){
  const r=await analyze(`function update(){${body}}update();`);
  assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 }
 const r=await analyze(`function update(){class Holder{static{var target=items.getItem('A');target.postUpdate('x');}}}update();`);
 assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
});

test('hoisted local receiver declarations never expose an outer const Item',async()=>{
 const r=await analyze(`const target=items.getItem('A');function update(){target.postUpdate('x');if(ok){var target=items.getItem('B');}}update();`);
 assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
});
test('local mutable-syntax receiver aliases retain the existing depth bound',async()=>{
 const source=[`var a0=items.getItem('A');`,...Array.from({length:40},(_,i)=>`var a${i+1}=a${i};`),`a40.postUpdate('x');`].join('');
 const r=await analyze(`function update(){${source}}update();`);
 assert.equal(r.operations.filter(x=>x.operation==='postUpdate').length,0);
 assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
});

test('module inventory records static import and re-export sources without loading them',async()=>{
 const r=await analyze(`import value from 'not-installed-one';export {value} from './two.js';export * from 'three';`);
 assert.deepEqual(r.moduleReferences.map(x=>[x.kind,x.specifier]),[['import','not-installed-one'],['export','./two.js'],['export','three']]);
 assert.equal(r.unresolvedModuleReferences.length,0);assert.equal(r.targetCodeExecuted,false);
});
test('module inventory follows bounded immutable require specifiers',async()=>{
 const r=await analyze(`const BASE='./helpers/';const MODULE=BASE+'reader.js';require(MODULE);`);
 assert.deepEqual(r.moduleReferences.map(x=>x.specifier),['./helpers/reader.js']);
 assert.equal(r.moduleReferences[0].kind,'require');assert.equal(r.moduleReferences[0].bindings[0].name,'MODULE');
 assert.equal(r.unresolvedModuleReferences.length,0);
});
test('unknown and spread require arguments remain explicit',async()=>{
 const r=await analyze(`require(runtimePath);require(...['hidden']);`);
 assert.equal(r.moduleReferences.length,0);assert.equal(r.unresolvedModuleReferences.length,2);
});
test('shadowed require is not attributed to the native loader',async()=>{
 const r=await analyze(`function f(require){require('not-proven');}f(loader);`);
 assert.equal(r.moduleReferences.length,0);assert.equal(r.unresolvedModuleReferences[0].reason,'shadowed_loader');
});
test('escaped loader aliases keep module completeness unqualified',async()=>{
 const r=await analyze(`const load=require;load('./hidden.js');register(require);`);
 assert.equal(r.moduleReferences.length,0);assert.equal(r.unresolvedModuleReferences.length,2);
 assert(r.unresolvedModuleReferences.every(x=>x.reason==='escaped_loader'));
});
test('loader resolution-only and unsupported namespaces remain explicit',async()=>{
 const r=await analyze(`require.resolve('./probe');module.require('./other');`);
 assert.equal(r.moduleReferences.length,0);assert.equal(r.unresolvedModuleReferences.length,2);
});
test('dynamic imports record source names and retain unknown targets',async()=>{
 const r=await analyze(`import('./known.js');import(runtimeName);`);
 assert.deepEqual(r.moduleReferences.map(x=>[x.kind,x.specifier]),[['dynamic_import','./known.js']]);
 assert.equal(r.unresolvedModuleReferences.length,1);
});
test('Java bridge types are host references rather than file modules',async()=>{
 const r=await analyze(`const TYPE='java.time.Instant';Java.type(TYPE);Java.type(runtimeType);`);
 assert.equal(r.moduleReferences.length,0);assert.deepEqual(r.hostReferences.map(x=>x.specifier),['java.time.Instant']);
 assert.equal(r.unresolvedModuleReferences.length,1);
});
test('shadowed and escaped Java bridges remain unqualified',async()=>{
 const r=await analyze(`function f(Java){Java.type('not-proven');}const bridge=Java;bridge.type('unknown');`);
 assert.equal(r.hostReferences.length,0);assert.equal(r.unresolvedModuleReferences.length,2);
});
test('comments and unrelated payloads cannot invent module references',async()=>{
 const r=await analyze(`// require('ignored')\nconst payload="require('ignored-too')";const obj={require:'ordinary'};`);
 assert.deepEqual(r.moduleReferences,[]);assert.deepEqual(r.hostReferences,[]);assert.deepEqual(r.unresolvedModuleReferences,[]);
});
test('opaque dynamic evaluation prevents a closed module inventory',async()=>{
 const r=await analyze(`eval(runtimeCode);new Function(runtimeBody);require('visible');`);
 assert.deepEqual(r.moduleReferences.map(x=>x.specifier),['visible']);
 assert.equal(r.unresolvedModuleReferences.filter(x=>x.reason==='dynamic_evaluation').length,2);
});
test('module specifiers retain the existing string and resolution bounds',async()=>{
 const r=await analyze(`require('${'x'.repeat(257)}');require('');`);
 assert.equal(r.moduleReferences.length,0);assert.equal(r.unresolvedModuleReferences.length,2);
});
test('typeof native loader names is an availability probe rather than an escaped loader',async()=>{
 const r=await analyze(`if(typeof Java!=='undefined')Java.type('java.time.Instant');if(typeof require==='function')require('openhab');`);
 assert.equal(r.loaderProbes.length,2);assert.equal(r.unresolvedModuleReferences.length,0);
 assert.deepEqual(r.moduleReferences.map(x=>x.specifier),['openhab']);assert.equal(r.hostReferences.length,1);
});
test('native loader property aliases and global namespace calls stay unresolved',async()=>{
 const r=await analyze(`globalThis.require('hidden');const load=module.require;load('other');`);
 assert.equal(r.moduleReferences.length,0);assert.equal(r.unresolvedModuleReferences.length,2);
});
test('shadowed typeof probes do not establish a native runtime namespace',async()=>{
 const r=await analyze(`function f(Java,require){return [typeof Java,typeof require];}`);
 assert.deepEqual(r.loaderProbes,[]);assert.deepEqual(r.hostReferences,[]);assert.deepEqual(r.moduleReferences,[]);
});
test('module paths from closed helper callers retain every source binding',async()=>{
 const r=await analyze(`function load(name){require(name);}load('openhab');load('./helper.js');`);
 assert.deepEqual(r.moduleReferences.map(x=>x.specifier),['openhab','./helper.js']);
 assert(r.moduleReferences.every(x=>x.bindings.some(y=>y.role==='closed_helper_parameter')));
 assert.equal(r.unresolvedModuleReferences.length,0);
});
test('one unknown helper caller prevents partial module closure',async()=>{
 const r=await analyze(`function load(name){require(name);}load('openhab');load(runtimeName);`);
 assert.equal(r.moduleReferences.length,0);assert.equal(r.unresolvedModuleReferences.length,1);
});
test('module reference lists never leak between analyzed sources',async()=>{
 await analyze(`require('first');Java.type('java.time.Instant');`);const r=await analyze(`require(runtimeName);`);
 assert.deepEqual(r.moduleReferences,[]);assert.deepEqual(r.hostReferences,[]);assert.equal(r.unresolvedModuleReferences.length,1);
});

test('closed string-record value loops retain each Item and source property',async()=>{
 const r=await analyze(`const POLICY={a:'A',b:'B'};for(const name of Object.values(POLICY)){items.getItem(name).postUpdate('OFF');}`);
 assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['A','B']);
 const proof=r.operations.find(x=>x.operation==='postUpdate'&&x.item==='B');
 assert.equal(proof.resolution,'closed_record_iteration');
 assert(proof.bindings.some(x=>x.role==='closed_record_iteration'&&x.property==='b'&&x.iteration==='values'));
});

test('record entry key/value correlation cannot manufacture cross-row targets',async()=>{
 const r=await analyze(`const P={A:'',B:''};for(const [key,value] of Object.entries(P)){items.getItem(key+value);}`);
 assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['A','B']);
 const paired=await analyze(`const P={x:'A',y:'B'};for(const [key,value] of Object.entries(P)){items.getItem(key+value);}`);
 assert.deepEqual(targets(paired),['xA','yB']);
 assert.equal(paired.operations.length,2);
});

test('loop Item receivers and closed helper parameters retain record evidence',async()=>{
 const r=await analyze(`const P={a:'A',b:'B'};function post(name){const item=items.getItem(name);item.postUpdate('x');}function run(){for(const name of Object.values(P)){post(name);}}run();`);
 assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['A','B']);
 assert(r.operations.filter(x=>x.operation==='postUpdate').every(x=>x.bindings.some(b=>b.role==='closed_record_iteration')));
});

test('record enumeration copies do not make the original record escape',async()=>{
 const r=await analyze(`const P={a:'A',b:'B'};register(Object.values(P).map(name=>name));for(const name of Object.values(P)){items.getItem(name);}`);
 assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['A','B']);
});

test('record mutation escape and dynamic evaluation invalidate iteration proofs',async()=>{
 for(const change of ["P.a='C';",'register(P);',"delete P.a;",'Object.defineProperty(P,"a",{value:"C"});',"eval('unknown');"]){
  const r=await analyze(`const P={a:'A',b:'B'};${change}for(const name of Object.values(P)){items.getItem(name);}`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});

test('mixed unknown or oversized record values cannot hide behind known alternatives',async()=>{
 for(const record of ["{a:'A',b:event.name}","{a:'A',b:42}","{a:'A',get b(){return 'B'}}",'{'+Array.from({length:65},(_,i)=>`k${i}:'A'`).join(',')+'}']){
  const r=await analyze(`const P=${record};for(const name of Object.values(P)){items.getItem(name);}`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});

test('shadowed replaced escaped or reflective Object enumerators are not intrinsic proofs',async()=>{
 for(const change of ['const Object=custom;',"Object.values=custom;",'const alias=Object;alias.values=custom;',
  'globalThis.Object.values=custom;','const root=globalThis;root[dynamic]=custom;',
  'Reflect.set(Object,"values",custom);','register(this);']){
  const r=await analyze(`const P={a:'A'};${change}for(const name of Object.values(P)){items.getItem(name);}`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});

test('unsupported loop bindings and optional or indirect enumerators remain unknown',async()=>{
 for(const [loop,target] of [["for(let name of Object.values(P))",'name'],['for(var name of Object.values(P))','name'],
  ['for(const [key,...rest] of Object.entries(P))','rest'],['for(const [key,name="B"] of Object.entries(P))','name'],
  ['for(const name of Object.values?.(P))','name'],['for(const name of Object?.values(P))','name'],
  ['for(const name of Object.values.call(null,P))','name'],['for(const name of Object.values(P,other))','name']]){
  const r=await analyze(`const P={a:'A'};${loop}{items.getItem(${target});}`);
  assert(r.unresolved.length);assert.deepEqual(targets(r),[]);
 }
});

test('source-level iterator replacement and writes cannot qualify literal record loops',async()=>{
 for(const change of ['Array.prototype[Symbol.iterator]=custom;','const symbol=Symbol.iterator;register(symbol);']){
  const r=await analyze(`const P={a:'A'};${change}for(const name of Object.values(P)){items.getItem(name);}`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
 const written=await analyze(`const P={a:'A'};for(const name of Object.values(P)){name='B';items.getItem(name);}`);
 assert.deepEqual(targets(written),[]);assert.equal(written.unresolved.length,1);
});

test('unsafe enumeration cannot leave a false direct record-property proof',async()=>{
 const r=await analyze(`const P={a:'A'};Object.values=custom;Object.values(P);items.getItem(P.a);`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
});

test('prototype and constructor aliases cannot replace recognized enumerators',async()=>{
 for(const change of ['({}).constructor.values=custom;','const C=({}).constructor;C.values=custom;',
  'const p={};p.__proto__.constructor.entries=custom;','alias.values=custom;']){
  const r=await analyze(`const P={a:'A'};${change}for(const name of Object.values(P)){items.getItem(name);}`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});

test('loop scope and full alternative bounds refuse shadowed self references and partial sets',async()=>{
 const self=await analyze(`const P={a:'A'};for(const P of Object.values(P)){items.getItem(P);}`);
 assert.deepEqual(targets(self),[]);assert.equal(self.unresolved.length,1);
 const rows=Array.from({length:64},(_,i)=>`k${i}:'A'`).join(',');
 const full=await analyze(`const P={${rows}};for(const name of Object.values(P)){items.getItem(name);}`);
 assert.equal(full.unresolved.length,0);assert.equal(full.operations.length,64);
 const limit=await analyze(`function run(value){const P={a:value,b:value};for(const name of Object.values(P)){items.getItem(name);}}`+Array.from({length:33},()=>"run('A');").join(''));
 assert.deepEqual(targets(limit),[]);assert.equal(limit.unresolved.length,1);
});

test('record iteration eligibility is isolated between analyzed sources',async()=>{
 const bad=await analyze(`const P={a:'A'};Object.values=custom;for(const name of Object.values(P)){items.getItem(name);}`);
 assert.deepEqual(targets(bad),[]);
 const good=await analyze(`const P={a:'A'};for(const name of Object.values(P)){items.getItem(name);}`);
 assert.equal(good.unresolved.length,0);assert.deepEqual(targets(good),['A']);
});

test('record iteration strings cannot masquerade as typed Item receivers',async()=>{
 const r=await analyze(`const P={a:'A'};for(const item of Object.values(P)){item.postUpdate('ON');}`);
 assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 const typed=await analyze(`const P={a:'A'};for(const name of Object.values(P)){const item=items.getItem(name);item.postUpdate('ON');}`);
 assert.equal(typed.unresolved.length,0);assert.deepEqual(targets(typed),['A']);
});

test('const arrow helpers retain closed literal callers',async()=>{
 const r=await analyze(`const read=name=>String(items.getItem(name).state);read('A');read('B');`);
 assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['A','B']);
 const proof=r.operations.find(x=>x.operation==='lookup');
 assert.equal(proof.bindings[0].functionName,'read');
 assert.equal(proof.bindings[0].scopeType,'ArrowFunctionExpression');
});

test('const function expressions retain lexical binding names',async()=>{
 for(const expression of ['function(name){return items.getItem(name).state;}',
  'function inner(name){return items.getItem(name).state;}']){
  const r=await analyze(`const read=${expression};read('A');`);
  assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['A']);
  assert(r.operations.every(x=>x.bindings.some(b=>b.functionName==='read')));
 }
});

test('typed Item returns through const arrows and function expressions preserve invocation identity',async()=>{
 for(const expression of ['name=>items.getItem(name)','name=>{return items.getItem(name);}',
  'function(name){return items.getItem(name);}']){
  const r=await analyze(`const item=${expression};item('A').postUpdate('x');item('B').sendCommand('OFF');`);
  assert.equal(r.unresolved.length,0);
  assert.deepEqual(r.operations.filter(x=>x.operation==='postUpdate').map(x=>x.item),['A']);
  assert.deepEqual(r.operations.filter(x=>x.operation==='sendCommand').map(x=>x.item),['B']);
 }
});

test('const helper chains and scalar records retain original caller correlation',async()=>{
 const r=await analyze(`const read=(a,b)=>items.getItem(a+b);const forward=(x,y)=>read(x,y);forward('A','');forward('','B');`);
 assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['A','B']);
 const record=await analyze(`const P={a:'A',b:'B'};const read=name=>items.getItem(name).state;for(const name of Object.values(P)){read(name);}`);
 assert.equal(record.unresolved.length,0);assert.deepEqual(targets(record),['A','B']);
});

test('const helper Item parameters require actual typed receivers',async()=>{
 const typed=await analyze(`const post=item=>item.postUpdate('x');post(items.getItem('A'));`);
 assert.equal(typed.unresolved.length,0);assert.deepEqual(targets(typed),['A']);
 for(const argument of ["'A'",'event.item','{}']){
  const r=await analyze(`const post=item=>item.postUpdate('x');post(${argument});`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});

test('one unknown caller or escape prevents partial const helper closure',async()=>{
 for(const use of ["read(event.name);",'register(read);','const alias=read;',"read.call(null,'B');",
  "read=other;",'read(...event.args);','read?.("B");']){
  const r=await analyze(`const read=name=>items.getItem(name);read('A');${use}`);
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});

test('mutable function bindings and exported const helpers remain unqualified',async()=>{
 for(const declaration of ['let read=name=>items.getItem(name);','var read=function(name){return items.getItem(name);};',
  'export const read=name=>items.getItem(name);']){
  const r=await analyze(declaration+"read('A');");
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});

test('const helper parameters cannot be mutated by bodies closures or defaults',async()=>{
 for(const declaration of ["const read=name=>{name='B';items.getItem(name);};",
  "const read=(name,other=(name='B'))=>items.getItem(name);",
  "const read=name=>{function change(){name='B';}change();items.getItem(name);};"]){
  const r=await analyze(declaration+"read('A');");
  assert.deepEqual(targets(r),[]);assert.equal(r.unresolved.length,1);
 }
});

test('const helper receivers refuse async generator and non-single-return bodies',async()=>{
 for(const expression of ['async name=>items.getItem(name)','function*(name){return items.getItem(name);}',
  'name=>{check();return items.getItem(name);}',"name=>event.ok?items.getItem(name):other"]){
  const r=await analyze(`const item=${expression};item('A').postUpdate('x');`);
  assert(!r.operations.some(x=>x.operation==='postUpdate'));
  assert(r.unresolved.some(x=>x.operation==='dynamic_postUpdate'));
 }
});

test('const helper recursion early references and dynamic evaluation remain unqualified',async()=>{
 for(const source of ["const read=name=>{items.getItem(name);read(name);};read('A');",
  "const read=function inner(name){items.getItem(name);inner(name);};read('A');",
  "read('A');const read=name=>items.getItem(name);",
  "const read=name=>items.getItem(name);eval('unknown');read('A');"]){
  const r=await analyze(source);assert.deepEqual(targets(r),[]);assert(r.unresolved.length);
 }
});

test('nested helper shadowing and named function parameter collisions stay lexical',async()=>{
 const r=await analyze(`const read=name=>items.getItem(name);read('Outer');function run(){const read=name=>items.getItem(name);read('Inner');}run();`);
 assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['Inner','Outer']);
 const same=await analyze(`const read=function inner(inner){items.getItem(inner);};read('A');`);
 assert.equal(same.unresolved.length,0);assert.deepEqual(targets(same),['A']);
});

test('const helper call alternatives and resolution depth remain bounded',async()=>{
 const many=await analyze(`const read=name=>items.getItem(name);`+Array.from({length:65},()=>"read('A');").join(''));
 assert.deepEqual(targets(many),[]);assert.equal(many.unresolved.length,1);
 const chain=Array.from({length:40},(_,i)=>39-i).map(i=>`const f${i}=name=>f${i+1}(name);`).join('');
 const deep=await analyze("const f40=name=>items.getItem(name);"+chain+"f0('A');");
 assert.deepEqual(targets(deep),[]);assert(deep.unresolved.length);
 const short=await analyze("const f4=name=>items.getItem(name);"+Array.from({length:4},(_,i)=>3-i).map(i=>`const f${i}=name=>f${i+1}(name);`).join('')+"f0('A');");
 assert.equal(short.unresolved.length,0);assert.deepEqual(targets(short),['A']);
});

test('closed loop values preserve outer helper invocation correlation',async()=>{
 const r=await analyze(`function run(a,b){const P={x:a,y:b};for(const [key,value] of Object.entries(P)){items.getItem(key+value);}}run('A','');run('','B');`);
 assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['x','xA','y','yB']);
});

test('shadowed inner record names and nested loops keep separate identities',async()=>{
 const r=await analyze(`const P={a:'A'};for(const name of Object.values(P)){items.getItem(name);{const P={b:'B'};for(const name of Object.values(P)){items.getItem(name);}}}`);
 assert.equal(r.unresolved.length,0);assert.deepEqual(targets(r),['A','B']);
 const nested=await analyze(`const P={a:'A',b:'B'};for(const x of Object.values(P)){for(const y of Object.values(P)){items.getItem(x+y);}}`);
 assert.deepEqual(targets(nested),['AA','AB','BA','BB']);
});
