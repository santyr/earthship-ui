import {it,expect,vi,afterEach} from 'vitest';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {sha256Fallback} from '../src/lib/household/stateSha256.js';
import {parseHouseholdState} from '../src/lib/household/state.js';
afterEach(()=>vi.unstubAllGlobals());
it.each([0,3,55,56,63,64,65,127,128,512*1024])('matches independent SHA-256 at %i bytes',length=>{
 const bytes=Uint8Array.from({length},(_,i)=>(i*37+13)%256);expect(sha256Fallback(bytes)).toBe(createHash('sha256').update(bytes).digest('hex'));
});
it('validates original Python state bytes without WebCrypto and still refuses corruption',async()=>{
 vi.stubGlobal('crypto',{});const raw=readFileSync(new URL('./fixtures/shared-state-forecast.json',import.meta.url),'utf8');const nowMs=Date.parse('2026-10-31T12:01:00Z');
 expect((await parseHouseholdState(raw,{nowMs}))?.forecast.products.length).toBeGreaterThan(0);
 expect(await parseHouseholdState(raw.replace('"value":70','"value":71'),{nowMs})).toBeNull();
});
