import {describe,it,expect} from 'vitest';
import {readFileSync} from 'node:fs';
import {webcrypto} from 'node:crypto';
import {parseHouseholdState,selectForecastProduct,selectHouseholdDomain} from '../src/lib/household/state.js';
const raw=readFileSync(new URL('./fixtures/shared-state.json',import.meta.url),'utf8');
const nowMs=Date.parse('2026-10-31T12:01:00Z');
describe('shared household state',()=>{
 it('accepts original Python canonical bytes',async()=>{const v=await parseHouseholdState(raw,{nowMs});expect(v?.state_id).toHaveLength(64);expect(selectHouseholdDomain(v,{domain:'thermal',nowMs})).toEqual({});});
 it('rejects changed root, unknown fields and duplicate keys',async()=>{expect(await parseHouseholdState(raw.replace('"event_count":0','"event_count":1'),{nowMs})).toBeNull();expect(await parseHouseholdState(raw.replace('{','{"unknown":1,'),{nowMs})).toBeNull();expect(await parseHouseholdState(raw.replace('{','{"schema":"duplicate",'),{nowMs})).toBeNull();});
 it('withdraws an expired product without mutating issued points',()=>{const product={target:'reported_soc',valid_until:'2026-10-31T12:01:00Z',intervals:[]};const state={forecast:{valid_until:product.valid_until,products:[product]}};expect(selectForecastProduct(state,{product:'reported_soc',nowMs})).toBeNull();expect(state.forecast.products[0]).toBe(product);});
});
it('refuses a re-sealed root carrying a corrupt nested snapshot identity',async()=>{
 const {createHash}=await import('node:crypto');let changed=raw.replace('"epoch":"synthetic"','"epoch":"changed"');
 const v=JSON.parse(changed);const marker=`,"state_id":"${v.state_id}"`;
 const hash=createHash('sha256').update(changed.replace(marker,'')).digest('hex');changed=changed.replace(v.state_id,hash);
 expect(await parseHouseholdState(changed,{nowMs})).toBeNull();
});
it('refuses depth tricks before parsing a usable state',async()=>{
 expect(await parseHouseholdState('{"x":'+ '['.repeat(65)+'0'+']'.repeat(65)+'}',{nowMs})).toBeNull();
});
it('expires one product independently while retaining another valid product',()=>{
 const v={forecast:{valid_until:'2026-10-31T12:15:00Z',products:[{target:'reported_soc',quality:'conditional',valid_until:'2026-10-31T12:01:00Z',intervals:[]},{target:'potential_pv',quality:'conditional',valid_until:'2026-10-31T12:15:00Z',intervals:[]}]}};
 expect(selectForecastProduct(v,{product:'reported_soc',nowMs})).toBeNull();expect(selectForecastProduct(v,{product:'potential_pv',nowMs})).not.toBeNull();
});
it('returns an immutable shared view so another consumer cannot change its identity',async()=>{
 const v=await parseHouseholdState(raw,{nowMs});expect(Object.isFrozen(v.snapshot)).toBe(true);expect(()=>{v.history.event_count=100;}).toThrow();
});
it('withdraws inapplicable storage while retaining its immutable issued values',()=>{
 const product={target:'reported_soc',quality:'conditional',valid_until:'2026-10-31T12:15:00Z',intervals:[{value:90}]};
 const state={forecast:{valid_until:product.valid_until,products:[product]},applicability:{products:{reported_soc:{available:false,reason:'bank_configuration_changed'}}}};
 expect(selectForecastProduct(state,{product:'reported_soc',nowMs})).toBeNull();expect(product.intervals[0].value).toBe(90);
});

it('selects only nominal bank percentage for the storage outlook',()=>{
 const state=JSON.parse(readFileSync(new URL('./fixtures/shared-state-full-forecast.json',import.meta.url),'utf8'));
 const query={product:'reported_soc',nowMs};
 const storage=state.forecast.products.find(p=>p.target===query.product);
 expect(selectForecastProduct(state,query)?.product_id).toBe(storage.product_id);
 for(const [key,value] of Object.entries({entity_id:'other_bank',physical_scope:'meter',unit:'Wh',temporal_kind:'interval_total'})){
   const changed=structuredClone(state);
   changed.forecast.products.find(p=>p.target===query.product)[key]=value;
   expect(selectForecastProduct(changed,query)).toBeNull();
 }
});
