import {derived} from 'svelte/store';
import {createRecommendationState} from './readTransport.js';
import {parseHouseholdState,HOUSEHOLD_STATE_MAX_BYTES} from './state.js';
/** Subscriber-owned shared GET. No inference, source fallback or command transport. */
export function createHouseholdState({load,now=Date.now}={}){
 const transport=createRecommendationState({load:load??(signal=>loadState(signal)),now});
 let generation=0;
 const verified=derived(transport.raw,($raw,set)=>{
  const current=++generation;set(null);
  if($raw!==null)parseHouseholdState($raw,{nowMs:now()}).then(v=>{if(current===generation)set(v);});
  return()=>{if(current===generation)generation++;};
 },null);
 return {subscribe:verified.subscribe,raw:transport.raw,clock:transport.clock};
}
async function loadState(signal){
 const r=await fetch('/api/household-state',{signal,cache:'no-store',redirect:'error'});
 if(!r.ok||!r.body?.getReader||Number(r.headers.get('content-length'))>HOUSEHOLD_STATE_MAX_BYTES){await r.body?.cancel();throw Error('State unavailable');}
 const reader=r.body.getReader(),decoder=new TextDecoder('utf-8',{fatal:true});let raw='',length=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;length+=value.byteLength;if(length>HOUSEHOLD_STATE_MAX_BYTES){await reader.cancel();throw Error('State too large');}raw+=decoder.decode(value,{stream:true});}return raw+decoder.decode();}
 finally{reader.releaseLock();}
}
export const householdState=createHouseholdState();
export const householdStateClock=householdState.clock;
