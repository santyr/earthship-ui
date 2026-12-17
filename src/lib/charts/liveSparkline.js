import {normalizeHistory} from './historyPipeline.js';
const finite=v=>typeof v==='number'&&Number.isFinite(v);
const units=['','°F','°C','%','inHg','hPa','mbar'];

// Persisted changes are a trend, not proof of acquisition cadence. Only this
// separately validated receipt can place the live endpoint or hold it to now.
export function freshReadingSparkline(rows,reading,nowMs,{allowedUnits=units}={}){
 const unchanged={data:rows,heldUntil:null,sourceEndpoint:null};
 if(reading?.fresh!==true||!finite(reading.value)||!finite(reading.receivedAt)||!finite(reading.expiresAt)||!finite(nowMs)||!(reading.receivedAt<=nowMs&&nowMs<reading.expiresAt))return unchanged;
 let history;try{history=normalizeHistory(rows,{allowedUnits});}catch{return unchanged;}
 const last=history.at(-1),point={time:reading.receivedAt,value:reading.value};
 if(last&&last.time>=point.time){
  if(last.time>nowMs||last.value!==point.value)return unchanged;
  point.time=last.time;
  return {data:rows,heldUntil:point.time<nowMs?nowMs:null,sourceEndpoint:point};
 }
 return {data:[...rows,{time:point.time,state:point.value}],heldUntil:point.time<nowMs?nowMs:null,sourceEndpoint:point};
}

