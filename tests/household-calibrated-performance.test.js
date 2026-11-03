import {expect,it} from 'vitest';
import {parseCalibratedPerformance} from '../src/lib/household/calibratedEnergy.js';
import {calibratedPerformance,CALIBRATED_NOW} from './fixtures/calibrated-energy.js';
it('keeps calibrated/raw SoC errors and actual AC coverage counts separate',()=>{
 const raw=JSON.stringify(calibratedPerformance()),v=parseCalibratedPerformance(raw,{nowMs:CALIBRATED_NOW});
 expect(v.by_horizon['1'].soc.mae_soc_pct.calibrated_pv).toBe(1);
 expect(v.by_horizon['1'].load.mae_kwh.current_ac).toBeNull();
 expect(v.by_horizon['6'].soc.count).toBe(0);
 expect(parseCalibratedPerformance(raw,{nowMs:CALIBRATED_NOW+3600000}).expired).toBe(true);
});
it.each(['authority','private','count','current','zero','future','digest','horizon','duplicate'])('refuses malformed %s outcome report',damage=>{
 const v=calibratedPerformance();
 if(damage==='authority')v.automatic_actuation=true;
 if(damage==='private')v.path='/private';
 if(damage==='count')v.by_horizon['1'].soc.attempted_count=0;
 if(damage==='current')v.by_horizon['1'].load.current_count=1;
 if(damage==='zero')v.by_horizon['6'].soc.mae_soc_pct.calibrated_pv=0;
 if(damage==='future')v.last_issue=new Date(CALIBRATED_NOW+1000).toISOString();
 if(damage==='digest')v.calibration_model_sha256='bad';
 if(damage==='horizon')v.by_horizon['2']=v.by_horizon['1'];
 let raw=JSON.stringify(v);if(damage==='duplicate')raw=raw.replace('{','{"graduated":false,');
 expect(parseCalibratedPerformance(raw,{nowMs:CALIBRATED_NOW})).toBeNull();
});

it('keeps a versioned policy on the public accuracy report',()=>{
 const v=calibratedPerformance();v.schema='earthship-household-calibrated-energy-performance/v2';v.calibration_policy_sha256='b'.repeat(64);
 expect(parseCalibratedPerformance(JSON.stringify(v),{nowMs:CALIBRATED_NOW})?.calibration_policy_sha256).toBe('b'.repeat(64));
});

function sharedPerformance() {
 return {...calibratedPerformance(),schema:'earthship-household-calibrated-energy-performance/v4',
  forecast_population:'confirmed_shared_independent_energy/v1',sampling_policy:'first_confirmed_independent_origin_per_utc_hour/v1'};
}
it('accepts separately identified shared performance and preserves expiry',()=>{
 const v=sharedPerformance(),raw=JSON.stringify(v);
 expect(parseCalibratedPerformance(raw,{nowMs:CALIBRATED_NOW})?.forecast_population).toBe(v.forecast_population);
 expect(parseCalibratedPerformance(raw,{nowMs:CALIBRATED_NOW+3600000})?.expired).toBe(true);
});
it('accepts missing shared storage calibration without manufacturing SoC errors',()=>{
 const v=sharedPerformance();v.calibration_model_sha256=null;
 v.by_horizon['1'].soc={attempted_count:1,count:0,mae_soc_pct:{calibrated_pv:null,raw_pv:null,hold_soc:null}};
 expect(parseCalibratedPerformance(JSON.stringify(v),{nowMs:CALIBRATED_NOW})).not.toBeNull();
 v.by_horizon['1'].soc.mae_soc_pct.hold_soc=0;
 expect(parseCalibratedPerformance(JSON.stringify(v),{nowMs:CALIBRATED_NOW})).toBeNull();
});
it.each(['population','policy','legacy_fields','unknown_calibration','missing_load_model'])('refuses inconsistent shared %s',damage=>{
 const v=sharedPerformance();
 if(damage==='population')v.forecast_population='legacy';
 if(damage==='policy')v.sampling_policy='best_score';
 if(damage==='legacy_fields')v.calibration_policy_sha256='a'.repeat(64);
 if(damage==='unknown_calibration')v.calibration_model_sha256=null;
 if(damage==='missing_load_model')v.model_version_count=0;
 expect(parseCalibratedPerformance(JSON.stringify(v),{nowMs:CALIBRATED_NOW})).toBeNull();
});
