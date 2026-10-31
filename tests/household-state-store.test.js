import {it,expect,vi,afterEach} from 'vitest';
import {readFileSync} from 'node:fs';
import {createHouseholdState} from '../src/lib/household/stateStore.js';
const raw=readFileSync(new URL('./fixtures/shared-state.json',import.meta.url),'utf8');
afterEach(()=>vi.useRealTimers());
it('shares transport, advances expiry clock while idle, aborts after final subscriber',async()=>{
 vi.useFakeTimers();vi.setSystemTime(new Date('2026-10-31T12:01:00Z'));const load=vi.fn(async()=>raw);const store=createHouseholdState({load,now:()=>Date.now()});
 const a=[],b=[],clocks=[];const stopA=store.subscribe(v=>a.push(v)),stopB=store.subscribe(v=>b.push(v)),stopClock=store.clock.subscribe(v=>clocks.push(v));
 await vi.waitFor(()=>expect(a.at(-1)?.state_id).toHaveLength(64));expect(load).toHaveBeenCalledTimes(1);expect(b.at(-1)?.state_id).toBe(a.at(-1).state_id);
 await vi.advanceTimersByTimeAsync(1000);expect(clocks).toHaveLength(2);stopA();stopB();stopClock();expect(load.mock.calls[0][0].aborted).toBe(true);
 await vi.advanceTimersByTimeAsync(60000);expect(load).toHaveBeenCalledTimes(1);
});
