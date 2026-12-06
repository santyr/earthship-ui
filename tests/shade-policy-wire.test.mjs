import assert from 'node:assert/strict'
import { EventEmitter } from 'node:events'
import { test } from 'node:test'
import { createPresentationHttp } from '../src/server/presentation/http.js'
import { createPresentationSnapshots } from '../src/server/presentation/snapshots.js'
import { createPresentationTransport } from '../src/lib/presentation/transport.js'

class Response extends EventEmitter {
  statusCode = 200
  chunks = []
  writableLength = 0
  headersSent = false
  setHeader() {}
  write(chunk) { this.headersSent = true; this.chunks.push(chunk) }
  end(body) { this.body = body; this.emit('close') }
  destroy() { this.destroyed = true; this.emit('close') }
}

const scope = 'shade-policy'
const phases = { holding: { label: 'Holding', tone: 'active' }, unknown: { label: 'Unknown', tone: 'warn' } }
const rows = ['kitchen', 'living', 'bathroom', 'bedroom'].map(id => ({ id, phases, commandContract: id+'-contract' }))
const date = offset => new Date(200000+offset).toISOString()
const initial = {data: { controls: rows }, provenance: { acquiredAt: date(0), policyGeneration: 12 }, validUntil: date(5000)}
const frame = chunk => JSON.parse(chunk.match(/^data: (.*)$/m)[1])

test('mode 7 sends identical shade phases once and keeps compatibility, clocks and contracts', () => {
  const snapshots = createPresentationSnapshots({now:()=>200000})
  const http = createPresentationHttp({snapshots, scopes:[scope,'controls']})
  function get(path) {
    const response = new Response()
    http.middleware({method:'GET',url:'/api/presentation/v1/'+path},response)
    return response
  }
  try {
    snapshots.publish(scope,initial)
    const old = get('events?scopes=shade-policy,controls&compact=5')
    const newer = get('events?scopes=shade-policy,controls&compact=7&batch=1')
    assert.equal(newer.statusCode,200)
    const full = frame(old.chunks[0])
    const packed = frame(newer.chunks[0]).find(value=>value.scope===scope)
    assert.deepEqual(frame(get(scope+'/events?compact=7').chunks[0]),packed)
    const {phases:shared,controls}=packed.data
    assert.deepEqual({ ...packed,data:{controls:controls.map(row=>({...row,phases:shared}))} },full)
    assert.deepEqual(JSON.parse(get(scope).body),full)
    assert.ok(Buffer.byteLength(JSON.stringify(packed))<Buffer.byteLength(JSON.stringify(full)))

    const renewal={...initial,provenance:{...initial.provenance,acquiredAt:date(125)},validUntil:date(5125)}
    snapshots.publish(scope,renewal)
    assert.match(newer.chunks.at(-1),/event: presentation-lease/)
    assert.deepEqual(frame(newer.chunks.at(-1)).provenance,renewal.provenance)
    const mixed={controls:[{...rows[0],phases:{holding:{label:'Wait',tone:'muted'}}},...rows.slice(1)]}
    snapshots.publish(scope,{...initial,data:mixed})
    assert.deepEqual(frame(newer.chunks.at(-1)).data,mixed)
    snapshots.unavailable(scope)
    assert.deepEqual(frame(newer.chunks.at(-1)),frame(old.chunks.at(-1)))
  } finally {
    http.close()
    snapshots.close()
  }
})

test('a shade-policy browser reconnects with the previous mode after an older server declines mode 7', async () => {
  const sources=[],timers=new Map()
  let seq=0
  class Source extends EventTarget {
    constructor(url) { super(); this.url=url; sources.push(this) }
    close() { this.closed=true }
  }
  const transport = createPresentationTransport({ EventSourceClass:Source, visibility:null,
    schedule(fn) { timers.set(++seq,fn); return seq }, cancel(id) { timers.delete(id) } })
  const seen=[]
  const stopPolicy=transport.scope(scope).subscribe(value=>seen.push(value))
  const stopControls=transport.scope('controls').subscribe(()=>{})
  try {
    await Promise.resolve()
    const first=sources.at(-1)
    assert.match(first.url,/compact=7/)
    first.dispatchEvent(new Event('error'))
    assert.equal(first.closed,true)
    const [key,retry]=[...timers].at(-1)
    timers.delete(key); retry()
    const fallback=sources.at(-1)
    assert.match(fallback.url,/compact=5/)
    const frame = new Event('presentation')
    frame.data=JSON.stringify({schema:'earthship-presentation/v1',scope,epoch:'previous-server',revision:1,
      status:'available',...initial})
    fallback.dispatchEvent(frame)
    assert.deepEqual(seen.at(-1).snapshot.data,initial.data)
  } finally {
    stopControls()
    stopPolicy()
    transport.close()
  }
  assert.equal(transport.statistics.timers,0)
})
