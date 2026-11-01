import {afterEach,beforeEach,expect,it,vi} from 'vitest';
const state=vi.hoisted(()=>({calls:[],raw:'',fail:false}));
vi.mock('node:child_process',()=>{
 const execFile=()=>{throw Error('unbounded callback path')};
 execFile[Symbol.for('nodejs.util.promisify.custom')]=async(command,args,options)=>{
  state.calls.push([command,args,{timeout:options.timeout,maxBuffer:options.maxBuffer}]);
  if(state.fail)throw Error('selected native cache missing');return {stdout:state.raw};
 };
 return {execFile};
});
import {terrainDaylightPlugin} from '../src/lib/weather/terrainDaylightServer.js';
const now=Date.parse('2026-11-01T07:15:00Z');
beforeEach(()=>{
 state.calls=[];state.fail=false;state.raw=JSON.stringify({schema:'earthship-terrain-daylight/v1',method:'native-five-minute-terrain-endpoint-mask/v1',
  day:'2026-11-01',timezone:'America/Denver',calculatedAt:'2026-11-01T07:15:00Z',dayStartAt:'2026-11-01T06:00:00Z',validUntil:'2026-11-02T07:00:00Z',
  geometryAvailableAt:'2026-11-01T06:00:00Z',geometrySha256:'a'.repeat(64),horizonSha256:'b'.repeat(64),sourceRuntimeSha256:'c'.repeat(64),
  daySeconds:90000,terrainSunlightSeconds:0,unobstructedSunlightSeconds:0,firstSunAt:null,lastSunAt:null,resolutionSeconds:300,
  confidence:'unvalidated_map_estimate',physical_calibration_qualified:false,automatic_actuation:false});
 vi.stubEnv('EARTHSHIP_UI_SOLAR_ROOT','/fixed-reader');
});
afterEach(()=>vi.unstubAllEnvs());
async function request({owner='native_preparer',method='GET',url='/api/terrain-daylight'}={}){
 vi.stubEnv('EARTHSHIP_UI_GEOMETRY_OWNER',owner);let handler;
 terrainDaylightPlugin({now:()=>now}).configureServer({middlewares:{use(fn){handler=fn}}});
 const result={headers:{}};
 const response={destroyed:false,setHeader(k,v){result.headers[k]=v},writeHead(status){result.status=status;return this},end(body){result.body=body}};
 await handler({method,url},response,()=>{result.next=true});return result;
}
it('runs only the selected read-only native cache reader with original bounded arguments',async()=>{
 const result=await request();expect(result.status).toBe(200);expect(JSON.parse(result.body).geometryAvailableAt).toBe('2026-11-01T06:00:00Z');
 expect(state.calls).toHaveLength(1);const [command,args,options]=state.calls[0];
 expect(command).toBe('/usr/bin/python3');expect(args).toContain('--native-owner');expect(args).not.toContain('--geometry-root');
 expect(args.some(v=>v.includes('daily-pv'))).toBe(false);expect(options.timeout).toBe(18000);expect(options.maxBuffer).toBe(16384);
 expect(args.slice(args.indexOf('--minimum-mib'),args.indexOf('--'))).toEqual(['--minimum-mib','256','--preferred-mib','512','--tasks','24','--seconds','15']);
});
it('withholds a missing native cache without consulting the legacy daily owner',async()=>{
 state.fail=true;expect((await request()).status).toBe(503);expect(state.calls).toHaveLength(1);
 expect(state.calls[0][1]).toContain('--native-owner');expect(state.calls[0][1]).not.toContain('--geometry-root');
});
it('keeps explicit legacy reversal and refuses unknown owner modes',async()=>{
 expect((await request({owner:'legacy_daily'})).status).toBe(200);expect(state.calls[0][1]).toContain('--geometry-root');
 state.calls=[];expect((await request({owner:'unrecognized'})).status).toBe(503);expect(state.calls).toHaveLength(0);
});
it('cannot select a source or start a worker through query parameters or mutations',async()=>{
 expect((await request({url:'/api/terrain-daylight?geometry-root=other'})).status).toBe(400);
 expect((await request({method:'POST'})).status).toBe(405);expect(state.calls).toHaveLength(0);
});
