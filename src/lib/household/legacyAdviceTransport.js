// Shared transport/liveness only; the household server owns all advice semantics.
export function createLegacyAdviceTransport({fetchImpl=fetch,visibility=globalThis.document,schedule=setTimeout,cancel=clearTimeout,monotonic=()=>performance.now()}={}){
 const listeners=new Set(),requests=new Set();let closed=false,epoch=0,poll=null,lease=null,reading=null,readingEpoch=-1,ticket=null,busy=false
 let state={snapshot:null,busy:false,notice:''},key=''
 const visible=()=>!visibility?.hidden
 const later=(fn,ms)=>{const t=schedule(fn,ms);t?.unref?.();return t}
 function publish(fields){state={...state,...fields,busy};const next=JSON.stringify([state.snapshot?.data,busy,state.notice]);if(next===key)return;key=next;for(const listener of listeners)listener(state)}
 function stop(){epoch++;cancel(poll);cancel(lease);poll=lease=null;for(const controller of requests)controller.abort()}
 async function request(path,body){
  const controller=new AbortController();requests.add(controller);const timeout=later(()=>controller.abort(),45000);let reader
  controller.signal.addEventListener('abort', () => cancel(timeout), { once: true })
  try{
   const response=await fetchImpl('/api/household-advice-'+path,{method:body?'POST':'GET',headers:{Accept:'application/json',...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{}),signal:controller.signal,cache:'no-store'})
   if(response.status===404)throw Object.assign(Error('Ticket expired'),{expired:true})
   if(!response.ok||!response.body||Number(response.headers.get('content-length'))>69632)throw Error('Advice unavailable')
   reader=response.body.getReader();let raw='',bytes=0;const decoder=new TextDecoder()
   while(true){const {done,value}=await reader.read();if(done)break;bytes+=value.byteLength;if(bytes>69632)throw Error('Advice exceeds bound');raw+=decoder.decode(value,{stream:true})}
   if(closed||controller.signal.aborted)throw Error('Advice transport stopped')
   return JSON.parse(raw+decoder.decode())
  }finally{controller.abort();void reader?.cancel().catch(()=>{});reader?.releaseLock();requests.delete(controller)}
 }
 function acceptOutcome(value){
  if(value.schema!=='earthship-advice-interaction/v1'||value.ticketId!==ticket||!['prepared','pending','confirmed','rejected','unknown'].includes(value.phase)||typeof value.notice!=='string'||value.notice.length>512)throw Error('Invalid advice outcome')
  publish({notice:value.notice});if(['confirmed','rejected'].includes(value.phase))ticket=null
 }
 function refresh(){
  if(closed||!listeners.size||!visible()||busy)return Promise.resolve()
  if(reading)return readingEpoch===epoch?reading:reading.then(()=>refresh())
  cancel(poll);poll=null;const generation=epoch,started=monotonic();readingEpoch=generation;let interval=3000
  reading=request('presentation').then(snapshot=>{
   if(generation!==epoch||closed||!visible())return
   if(snapshot.schema!=='earthship-legacy-advice-view/v1'||snapshot.data?.schema!=='earthship-legacy-advice-presentation/v1'||!Number.isInteger(snapshot.leaseMs)||snapshot.leaseMs<1||snapshot.leaseMs>5000||!Number.isInteger(snapshot.refreshAfterMs)||snapshot.refreshAfterMs<1||snapshot.refreshAfterMs>3000)throw Error('Invalid advice view')
   const remaining=snapshot.leaseMs-Math.max(0,monotonic()-started);if(remaining<=0)throw Error('Expired presentation')
   interval=snapshot.refreshAfterMs;cancel(lease);publish({snapshot});lease=later(()=>{lease=null;publish({snapshot:null})},remaining)
  }).catch(()=>{if(generation===epoch&&!closed){cancel(lease);lease=null;publish({snapshot:null})}}).then(async()=>{
   if(generation!==epoch||closed||!visible()||!ticket)return
   const id=ticket
   try{const outcome=await request('interactions/view',{ticketId:id});if(generation===epoch&&ticket===id&&!closed)acceptOutcome(outcome)}catch(error){if(error.expired&&ticket===id)ticket=null}
  }).finally(()=>{reading=null;if(!closed&&listeners.size&&visible()&&!busy)poll=later(()=>{poll=null;void refresh()},generation===epoch?interval:0)})
  return reading
 }
 function changed(){stop();publish({snapshot:null,...(busy?{notice:'Record outcome unknown. No retry was sent.'}:{})});if(visible())void refresh()}
 return {
  subscribe(listener){if(closed||listeners.size>=8||listeners.has(listener))throw Error('Advice subscription unavailable');listeners.add(listener);listener(state)
   if(listeners.size===1){visibility?.addEventListener('visibilitychange',changed);void refresh()}
   return()=>{listeners.delete(listener);if(!listeners.size){visibility?.removeEventListener('visibilitychange',changed);stop();ticket=null;publish({snapshot:null,notice:''})}}
  },
  async submit(input){
   if(closed||busy||!listeners.size||!visible())return
   busy=true;stop();const generation=epoch;publish({snapshot:null,notice:'Saving human record…'})
   try{
    const prepared=await request('interactions/prepare',input)
    if(closed||generation!==epoch)return
    if(prepared.schema!=='earthship-advice-interaction/v1'||!/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(prepared.ticketId))throw Error('Invalid ticket')
    ticket=prepared.ticketId
    const outcome=await request('interactions/submit',{ticketId:ticket})
    if(!closed&&generation===epoch)acceptOutcome(outcome)
   }catch{if(!closed&&listeners.size&&generation===epoch)publish({notice:'Record outcome unknown. No retry was sent.'})}
   finally{busy=false;if(!closed){publish({});void refresh()}}
  },refresh,
  close(){closed=true;stop();visibility?.removeEventListener('visibilitychange',changed);listeners.clear();state={snapshot:null,busy:false,notice:''}},
  get statistics(){return {subscribers:listeners.size,requests:requests.size,busy,closed}}
 }
}
export const legacyAdvicePresentation=createLegacyAdviceTransport()
