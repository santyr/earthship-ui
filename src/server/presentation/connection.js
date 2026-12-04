// Backend upstream transport health, independent of item/source freshness.
// Shares the already-owned fixed-topic SSE reader; opens no additional stream.
export function createConnectionProducer({events,snapshots,now=Date.now,schedule=setTimeout,cancel=clearTimeout}){
 let running=false,stopEvents=null,timer=null,generation,attempted=false
 function project(){
  cancel(timer);timer=null;if(!running)return
  const connected=events.statistics.connected===true
  const text=connected?'live':attempted?'offline':'connecting',color=connected?'#22c55e':attempted?'#ef4444':'#eab308'
  const at=now()
  snapshots.publish('connection-status',{data:{text,color,label:`openHAB connection: ${text}`},validUntil:new Date(at+30000).toISOString(),
   provenance:{transport:'server fixed-topic OpenHAB SSE',connected,observedAt:at,meaning:'transport liveness only; item freshness is evaluated independently'}},generation)
  timer=schedule(project,15000);timer?.unref?.()
 }
 return {start(){if(running)return;running=true;generation=snapshots.begin('connection-status');stopEvents=events.subscribe(event=>{if(['connected','disconnected'].includes(event.type)){attempted=true;project()}});project()},
  close(){running=false;stopEvents?.();cancel(timer);timer=null}}
}
