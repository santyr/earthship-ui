// Transport/liveness only. All values, labels, units, availability and actions
// are prepared or validated by the existing household/OpenHAB server.
async function boundedResponseText(response) {
 const reader=response.body?.getReader();if(!reader)throw Error('Empty transport');
 let size=0;const chunks=[];
 try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>8192){await reader.cancel();throw Error('Transport bound');}chunks.push(value);}}
 finally{reader.releaseLock();}
 const bytes=new Uint8Array(size);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.byteLength;}
 return new TextDecoder().decode(bytes);
}
export function createSkylightTransport({onView,onStatus,fetchImpl=fetch,visibility=document,clock=()=>performance.now(),schedule=setTimeout,cancel=clearTimeout}={}) {
 let closed=false,pending=null,poll=null,lease=null,generation=0;
 let viewKey=null;
 function clear(){cancel(poll);cancel(lease);poll=lease=null;}
 function abortPending(){
  if(!pending)return;
  cancel(pending.deadline);
  pending.controller.abort();
  pending=null;
 }
 function withdraw(label){viewKey=null;onView(null);onStatus(label);}
 async function refresh(){
  if(closed||visibility.hidden)return;
  cancel(poll);poll=null;if(pending)return pending.task;
  const current=++generation,controller=new AbortController(),started=clock();
  const deadline=schedule(()=>controller.abort(),5000);
  const request={controller,deadline,task:null};
  pending=request;
  request.task=(async()=>{
   let response;
   try{
    response=await fetchImpl('/api/skylights/v1/view',{signal:controller.signal,cache:'no-store'});
    if(!response.ok)throw Error('Unavailable');const text=await boundedResponseText(response);
    const frame=JSON.parse(text);if(frame.schema!=='earthship-skylights-http/v1'||!Number.isInteger(frame.leaseMs)||frame.leaseMs<=0||frame.leaseMs>20000)throw Error('Transport lease');
    const remaining=frame.leaseMs-Math.max(0,clock()-started);if(remaining<=0)throw Error('Transport lease elapsed');
    if(closed||current!==generation||visibility.hidden)return;
    const view=frame.presentation?.data;
    if(!view||typeof view!=='object'||Array.isArray(view))throw Error('Invalid prepared view');
    const nextKey=JSON.stringify(view);
    cancel(lease);
    // Renew the transport lease independently of rendering an unchanged view.
    if(nextKey!==viewKey){viewKey=nextKey;onView(view);onStatus('');}
    lease=schedule(()=>{lease=null;withdraw('Skylights unavailable; awaiting current data');},remaining);
   }catch{if(!closed&&current===generation&&!visibility.hidden){cancel(lease);lease=null;withdraw('Skylights unavailable');}}
   finally{
    // Failure responses also own a body. Release it explicitly rather than
    // waiting for garbage collection after a hidden tab or route teardown.
    controller.abort();void response?.body?.cancel().catch(()=>{});
    cancel(deadline);if(pending?.controller===controller)pending=null;if(!closed&&!visibility.hidden&&current===generation)poll=schedule(refresh,10000);}
  })();return request.task;
 }
 function changed(){generation++;clear();abortPending();withdraw(visibility.hidden?'':'Loading Skylights…');if(!visibility.hidden)refresh();}
 visibility.addEventListener('visibilitychange',changed);refresh();
 return {refresh,close(){if(closed)return;closed=true;generation++;clear();abortPending();viewKey=null;visibility.removeEventListener('visibilitychange',changed);onView(null);}};
}
