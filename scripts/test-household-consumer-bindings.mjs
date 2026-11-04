import test from 'node:test';
import assert from 'node:assert/strict';
const analyze=async source=>(await import('./household-consumer-bindings.mjs')).analyzeItemBindings(source,{itemNames:['A','B','C','Outer','Inner','BMS_SOC']});
const targets=result=>[...new Set(result.operations.map(x=>x.item))].sort();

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
