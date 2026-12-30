import { inventory } from '../scripts/review_openhab_consumers.mjs'
import { test } from 'node:test'
import assert from 'node:assert/strict'

test('installed tokens, declared inputs and dynamic operations remain distinct', () => {
  const script = "const a = items.getItem('Forecast_X'); a.sendCommand('fixture-value'); " +
    "items.getItem(prefix+'X'); items.getItem('Room').postUpdate(3); throw Error('must not execute')"
  const result = inventory({ names:['Room','Forecast_X','Old'],
    rules:[{ uid:'ruleOne', triggers:[{type:'core.ItemStateChangeTrigger',configuration:{itemName:'Room'}}],
      actions:[{type:'script.Action', configuration:{script}}] }],
    pages:[{uid:'overview',config:{value:'=items.Old.state'}}],
    files:[{name:'opaque.js',source:'broken( Old'}] })
  const [r,file,page]=result.entries
  assert.equal(result.execution_verified,false)
  assert.equal(r.declared[0].item,'Room')
  const parsed=r.sources[0]
  assert.deepEqual(parsed.literalCalls.filter(o=>o.op==='postUpdate').map(o=>o.item),['Room'])
  assert.ok(parsed.unresolved.some(o=>o.op==='getItem'))
  assert.ok(parsed.unresolved.some(o=>o.op==='sendCommand'))
  assert.equal(file.sources[0].parsed,false)
  assert.deepEqual(page.items,['Old'])
  assert.doesNotMatch(JSON.stringify(result),/fixture-value|must not execute/)
})

test('installed shims on disk do not establish that a page still refers to them', () => {
  const result = inventory({names:[],rules:[],
    pages:[{uid:'first', url:'/static/example.html'},{uid:'second', url:'/rest/example.html'}],
    documents:[{name:'example.html',source:"target.hash = '/shared-summary'"}]})
  assert.deepEqual(result.entries.map(x=>x.documents), [undefined,['example.html'],[]])
  assert.equal(result.entries[0].routeCandidate,'/shared-summary')
  assert.throws(()=>inventory({names:['X','X'],rules:[]}))
})
