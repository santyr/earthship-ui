import { expect, it } from 'vitest';
import { pvPerformance, PV_REPORT_NOW } from './fixtures/daily-pv-performance.js';
import { parsePvPerformance } from '../src/lib/energy/pvPerformance.js';
it('preserves separate PV model/policy cohorts, measured coverage and zero-evidence nulls',()=>{
  for(const collecting of [true,false]){
    const v=pvPerformance({collecting});const parsed=parsePvPerformance(JSON.stringify(v),{nowMs:PV_REPORT_NOW});
    expect(parsed.cohorts).toEqual(v.cohorts);expect(parsed.expired).toBe(false);
  }
  expect(parsePvPerformance(pvPerformance(),{nowMs:PV_REPORT_NOW+3*3600000}).expired).toBe(true);
  expect(parsePvPerformance(pvPerformance(),{nowMs:PV_REPORT_NOW+2*3600000}).expired).toBe(true);
});
it.each(['private','authority','zeroEvidence','counts','duration','postOrigin','future','window','cohortDuplicate'])('refuses invalid or expanded PV report: %s',damage=>{
  const v=pvPerformance();
  if(damage==='private')v.original_path='/operator-private';
  if(damage==='authority')v.automatic_actuation=true;
  if(damage==='zeroEvidence'){v.cohorts[0].eligible_bins=0;v.cohorts[0].censored_bins=24;v.cohorts[0].adjusted_bins=0;v.cohorts[0].covered_seconds=0;}
  if(damage==='counts')v.cohorts[0].censored_bins=25;
  if(damage==='duration')v.cohorts[0].covered_seconds=4000;
  if(damage==='postOrigin')v.cohorts[0].last_issue='2026-10-20T14:00:00Z';
  if(damage==='future')v.generated_at='2026-10-20T14:00:00Z';
  if(damage==='window')v.scored_hours=500;
  if(damage==='cohortDuplicate')v.cohorts.push({...v.cohorts[0]});
  expect(parsePvPerformance(v,{nowMs:PV_REPORT_NOW})).toBeNull();
});

it('preserves component fitting procedure, measured cohort and local dates without independence claims',async()=>{
  const {componentPvPerformance}=await import('./fixtures/daily-pv-performance.js');
  const v=componentPvPerformance();
  expect(parsePvPerformance(v,{nowMs:PV_REPORT_NOW})?.cohorts).toEqual(v.cohorts);
  for(const damage of ['population','missingProcedure','mixedVersion']){
    const bad=componentPvPerformance();
    if(damage==='population')bad.cohorts[0].metric_population='observed_daily_kwh';
    if(damage==='missingProcedure')bad.cohorts[0].procedure_sha256=null;
    if(damage==='mixedVersion')bad.cohorts[0].independent_target_days=1;
    expect(parsePvPerformance(bad,{nowMs:PV_REPORT_NOW})).toBeNull();
  }
});

it('accepts selected interval scores separately, with unavailable raw baseline',async()=>{
  const {componentPvPerformance}=await import('./fixtures/daily-pv-performance.js');
  const v=componentPvPerformance();v.schema='earthship-pv-potential-performance/v3';
  Object.assign(v.cohorts[0],{metric_population:'selected_array_dc_original_five_minute_power',
    calibration_policy_sha256:null,solar_grid_sha256:null,baseline_rule:null,baseline_mae_w:null,adjusted_bins:0});
  expect(parsePvPerformance(v,{nowMs:PV_REPORT_NOW})?.cohorts).toEqual(v.cohorts);
  for(const change of [{baseline_mae_w:0},{adjusted_bins:1},{procedure_sha256:null},{measurement_cohort_sha256:null},{target_timezone:'UTC'}]){
    const bad=structuredClone(v);Object.assign(bad.cohorts[0],change);
    expect(parsePvPerformance(bad,{nowMs:PV_REPORT_NOW})).toBeNull();
  }
  const old=structuredClone(v);old.schema='earthship-pv-potential-performance/v2';
  expect(parsePvPerformance(old,{nowMs:PV_REPORT_NOW})).toBeNull();
});
