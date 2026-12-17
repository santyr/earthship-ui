// Existing household HTTP process: bounded OpenHAB acquisition and explicit
// lighting interactions. Domain presentation comes from the OpenHAB owner.
import { CONTROL_CATALOG } from '../lib/controls/catalog.js';
import { createDemandPresentationSource } from './presentation/demandSource.js';
const ITEM = 'LivingRoom_Skylights_Presentation_JSON';
const PREFIX = '/api/skylights/v1/';
const SCOPE = 'skylights';
const TARGETS = Object.freeze({power:CONTROL_CATALOG.skylights.commandItem,brightness:'LivingRoom_Skylights_Brightness',temperature:'LivingRoom_Skylights_ColorTemperature',circadian:'LivingRoomCircadian_Enable'});
class HttpError extends Error { constructor(status,message){super(message);this.status=status;} }
export function lightingCommand(input, presentation) {
  if (!input || typeof input !== 'object' || Array.isArray(input) || Object.keys(input).sort().join(',') !== 'action,value' || !Object.hasOwn(TARGETS,input.action)) throw new HttpError(400,'Invalid lighting interaction');
  const {action,value}=input;
  if(action==='power'||action==='circadian') {
    if(typeof value!=='boolean')throw new HttpError(400,'Expected explicit on/off choice');
    if(action==='power'&&!presentation?.data?.available)throw new HttpError(503,'Current Skylight observations unavailable');
    return {item:TARGETS[action],command:value?'ON':'OFF'};
  }
  if(!presentation?.data?.available)throw new HttpError(503,'Current Skylight observations unavailable');
  const field=presentation.data[action];
  if(!field?.enabled)throw new HttpError(409,'Disable circadian before changing white temperature');
  if(typeof value!=='string'||!/^\d+(?:\.\d+)?$/.test(value))throw new HttpError(400,'Expected a numeric control value');
  const number=Number(value);
  if(!Number.isInteger(number)||number<field.min||number>field.max)throw new HttpError(400,'Control value outside device bounds');
  return {item:TARGETS[action],command:action==='temperature'?`${number} K`:String(number)};
}
export function decodePresentation(item, nowMs=Date.now()) {
  if(typeof item?.state!=='string'||Buffer.byteLength(item.state)>4096)throw new HttpError(503,'Skylight presentation unavailable');
  let snapshot;try{snapshot=JSON.parse(item.state);}catch{throw new HttpError(503,'Skylight presentation unavailable');}
  if(snapshot?.schema!=='earthship-skylights-presentation/v1'||!Number.isSafeInteger(snapshot.generatedAt)||!Number.isSafeInteger(snapshot.validUntil)||snapshot.generatedAt>nowMs||snapshot.validUntil<=nowMs||snapshot.validUntil-snapshot.generatedAt>30000||snapshot.data?.available!==true)throw new HttpError(503,'Skylight presentation expired or unavailable');
  const d=snapshot.data;
  const booleanField=x=>x&&typeof x.checked==='boolean'&&typeof x.enabled==='boolean';
  const numericField=(x,min,max)=>x&&Number.isFinite(x.value)&&x.value>=min&&x.value<=max&&x.min===min&&x.max===max&&Number.isFinite(x.step)&&x.step>0&&typeof x.enabled==='boolean'&&typeof x.label==='string'&&x.label.length<=256;
  if(typeof d.power?.label!=='string'||d.power.label.length>256||!booleanField(d.power)||!booleanField(d.circadian)||!numericField(d.brightness,0,100)||!numericField(d.temperature,2700,6500)||typeof d.statusLabel!=='string'||d.statusLabel.length>256||typeof d.circadian.label!=='string'||d.circadian.label.length>512||typeof d.installationLabel!=='string'||d.installationLabel.length>256)throw new HttpError(503,'Malformed prepared lighting fields');
  return {schema:'earthship-skylights-http/v1',leaseMs:Math.min(20000,snapshot.validUntil-nowMs),presentation:snapshot};
}
async function boundedText(response, ceiling) {
  if(!response.body)return '';
  let size=0;const chunks=[];
  for await(const chunk of response.body){size+=chunk.byteLength;if(size>ceiling)throw new HttpError(502,'Upstream response exceeds lighting bound');chunks.push(Buffer.from(chunk));}
  return Buffer.concat(chunks).toString('utf8');
}
export function createSkylightMiddleware({upstream,authorization,releaseMode='safe-compat',fetchImpl=fetch,now=Date.now,
  schedule=setTimeout,cancel=clearTimeout}={}) {
  const base=String(upstream).replace(/\/$/,'');let cache=null,pending=null,closed=false,activeViews=0,commandBusy=false, acquisition=0;
  const controllers=new Set();
  const commandsEnabled = ['safe-compat','full'].includes(releaseMode);
  async function request(path,{method='GET',body}={}) {
    const controller=new AbortController();controllers.add(controller);
    const timeout=setTimeout(()=>controller.abort(),5000);timeout.unref?.();
    try {
      const response=await fetchImpl(base+'/rest/'+path,{method,body,signal:controller.signal,headers:{...(authorization?{Authorization:authorization}:{}),Accept:method==='GET'?'application/json':'*/*',...(method==='POST'?{'Content-Type':'text/plain'}:{})}});
      if(!response.ok)throw new HttpError(502,'OpenHAB lighting request failed');
      const text=await boundedText(response,8192);return method==='GET'?JSON.parse(text):null;
    } catch(error){if(error instanceof HttpError)throw error;throw new HttpError(503,'OpenHAB lighting connection unavailable');}
    finally{controller.abort();clearTimeout(timeout);controllers.delete(controller);}
  }
  async function view() {
    if(closed)throw new HttpError(503,'Lighting owner closed');
    if(cache&&now()<cache.until)return decodePresentation(cache.item,now());
    const generation = acquisition;
    pending ??= request('items/'+ITEM).then(item => {
      if (closed) throw new HttpError(503,'Lighting owner closed');
      if (generation === acquisition) cache = { item, until: now()+500 };
      return { item, generation };
    }).finally(() => { pending = null; });
    const result = await pending;
    if (result.generation !== acquisition) return view();
    return decodePresentation(result.item, now());
  }
  async function preparedView() {
    const value = await view();
    if (commandsEnabled) return value;
    const copy = structuredClone(value);
    for (const field of ['power','brightness','temperature','circadian']) copy.presentation.data[field].enabled = false;
    return copy;
  }
  const source = createDemandPresentationSource({
    scope: SCOPE, now, schedule, cancel, pollMs: 10000, maxBytes: 8192,
    async read() {
      const { presentation } = await preparedView();
      return {
        data: presentation.data,
        provenance: { item: ITEM, generatedAt: new Date(presentation.generatedAt).toISOString() },
        validUntil: new Date(presentation.validUntil).toISOString(),
      };
    },
  });
  function reply(res,status,value){if(res.destroyed||res.writableEnded)return;const raw=JSON.stringify(value);res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(raw);}
  async function middleware(req,res,next) {
    const path=(req.url||'').split('?')[0];if(!path.startsWith(PREFIX))return next();
    let counted=false,ownedCommand=false;
    try {
      if(closed)throw new HttpError(503,'Lighting owner closed');
      if(path===PREFIX+'view') {
        if(req.method!=='GET')throw new HttpError(405,'GET required');
        if(activeViews>=16)throw new HttpError(503,'Lighting view capacity reached');
        activeViews++;counted=true;
        return reply(res,200,await preparedView());
      }
      if(path!==PREFIX+'commands')throw new HttpError(404,'Unknown lighting endpoint');
      if(req.method!=='POST')throw new HttpError(405,'POST required');
      if(!commandsEnabled)throw new HttpError(503,'Controls unavailable during maintenance');
      if(commandBusy)throw new HttpError(409,'A lighting request is already pending');
      if(!String(req.headers['content-type']||'').startsWith('application/json'))throw new HttpError(415,'JSON required');
      commandBusy=true;ownedCommand=true;let raw='';
      for await(const chunk of req){raw+=chunk;if(Buffer.byteLength(raw)>512)throw new HttpError(413,'Lighting interaction too large');}
      let input;try{input=JSON.parse(raw);}catch{throw new HttpError(400,'Invalid JSON');}
      const frame=input?.action==='circadian'?null:(await view()).presentation;
      const command=lightingCommand(input,frame);
      await request('items/'+command.item,{method:'POST',body:command.command});cache=null;acquisition++;
      source.refresh();
      return reply(res,202,{accepted:true,meaning:'Submitted to the configured OpenHAB light Item; actual observations remain separate.'});
    } catch(error){return reply(res,error instanceof HttpError?error.status:503,{error:error instanceof HttpError?error.message:'Lighting unavailable'});}
    finally{if(counted)activeViews--;if(ownedCommand)commandBusy=false;}
  }
  return {middleware,source,close(){closed=true;cache=null;source.close();for(const controller of controllers)controller.abort();controllers.clear();},statistics(){return {activeViews,commandBusy,pendingRead:Boolean(pending),cachedRecords:cache?1:0,activeRequests:controllers.size,watchers:source.watchers};}};
}
export function skylightsPlugin(options) {
  const owner = createSkylightMiddleware(options);
  return {name:'household-skylights',presentationSources:new Map([[SCOPE,owner.source]]),
    configureServer(server){server.middlewares.use(owner.middleware);server.httpServer?.once('close',()=>owner.close());},
    closeBundle(){owner.close();}};
}
