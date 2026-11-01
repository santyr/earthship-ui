import {it,expect} from 'vitest';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {parseHouseholdState,selectHouseholdAdvice} from '../src/lib/household/state.js';
import {wireTree,verifyWireIdentity} from '../src/lib/household/stateIntegrity.js';
const raw=readFileSync(new URL('./fixtures/shared-state-forecast.json',import.meta.url),'utf8');
const nowMs=Date.parse('2026-10-31T12:01:00Z');
const sha=s=>createHash('sha256').update(s).digest('hex');
const sorted=value=>Array.isArray(value)?value.map(sorted):value&&typeof value==='object'?Object.fromEntries(Object.keys(value).sort().map(k=>[k,sorted(value[k])])):value;
// Reseal only the synthetic advisory and root, preserving every original
// product/snapshot byte, including Python float spellings.
function changedAdvice(mutate){
 const a=JSON.parse(raw).advisories;mutate(a);delete a.advisory_id;
 a.advisory_id=sha(JSON.stringify(sorted(a)));
 const node=wireTree(raw).fields.get('advisories');let next=raw.slice(0,node.start)+JSON.stringify(sorted(a))+raw.slice(node.end);
 const root=wireTree(next),entry=root.fields.get('state_id');let left=entry.keyStart,right=entry.end;
 if(next[right]===',')right++;else left--;
 const id=sha(next.slice(root.start,left)+next.slice(right,root.end));
 next=next.slice(0,entry.start)+JSON.stringify(id)+next.slice(entry.end);
 return next;
}
it.each([
 ['snapshot',a=>{a.input_snapshot_id='f'.repeat(64);}],
 ['scenario',a=>{a.scenario_id='other';}],
 ['policy',a=>{a.policy_id='invalid';}],
 ['suggestion shape',a=>{a.suggestions=[{text:123,domains:['energy']}];}],
 ['domain',a=>{a.suggestions=[{text:'text',domains:['unknown']}];}],
 ['minimum',a=>{a.outlook.minimum_soc_pct=true;}],
 ['expiry',a=>{a.valid_until=a.outlook.valid_until='2026-10-31T12:20:00Z';}],
 ['outlook clock',a=>{a.outlook.minimum_at='not-a-time';}],
])('refuses validly identified advisory with invalid %s',async(_name,mutate)=>{
 const changed=changedAdvice(mutate),v=JSON.parse(changed),wire=wireTree(changed);
 expect(await verifyWireIdentity(changed,wire,'state_id',v.state_id)).toBe(true);
 expect(await verifyWireIdentity(changed,wire.fields.get('advisories'),'advisory_id',v.advisories.advisory_id)).toBe(true);
 expect(await parseHouseholdState(changed,{nowMs})).toBeNull();
});
it('honors the original shorter advice expiry and filters domains',async()=>{
 const changed=changedAdvice(a=>{a.valid_until=a.outlook.valid_until='2026-10-31T12:02:00Z';a.suggestions=[{text:'Preserve essential loads.',domains:['energy']}];});
 const state=await parseHouseholdState(changed,{nowMs});expect(state).not.toBeNull();
 expect(selectHouseholdAdvice(state,{domain:'energy',nowMs}).suggestions[0].text).toBe('Preserve essential loads.');
 expect(selectHouseholdAdvice(state,{domain:'shades',nowMs}).suggestions).toEqual([]);
 expect(selectHouseholdAdvice(state,{nowMs:Date.parse('2026-10-31T12:02:00Z')})).toBeNull();
 expect(selectHouseholdAdvice(state,{nowMs:NaN})).toBeNull();
});
it('selectors refuse malformed cached advice without throwing',async()=>{
 const state=structuredClone(await parseHouseholdState(raw,{nowMs}));state.advisories.suggestions={};
 expect(selectHouseholdAdvice(state,{nowMs})).toBeNull();
});

it('withdraws advice when its cached parent clock is invalid',async()=>{
 const state=structuredClone(await parseHouseholdState(raw,{nowMs}));state.forecast.valid_until='invalid';
 expect(selectHouseholdAdvice(state,{nowMs})).toBeNull();
});
