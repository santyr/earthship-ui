import {expect,it} from 'vitest';
import {forecastWind,forecastPrecipitation,precipitationMetric,forecastCondition} from '../src/lib/weather/presentation.js';

it('summarizes only valid hourly wind forecasts in mph, preserving calm',()=>{
 expect(forecastWind([{windMph:0},{windMph:12.3},{windMph:null},{windMph:-1},{windMph:NaN}]))
  .toMatchObject({text:'Wind 0–12 mph',minimum:0,maximum:12.3,count:2});
 expect(forecastWind([{windMph:0}]).text).toBe('Wind 0 mph');
 expect(forecastWind([{windMph:null},{windMph:-1},{windMph:'12'}])).toBeNull();
});
it('keeps local hourly mean and native instantaneous wind scope explicit',()=>{
 expect(forecastWind([{windMph:4,windStatistic:'local_hour_mean'}]).title).toContain('local hourly mean');
 expect(forecastWind([{windMph:4,windStatistic:'native_instantaneous'}]).title).toContain('native instantaneous');
 expect(forecastWind([{windMph:4,windStatistic:'local_hour_mean'},{windMph:8,windStatistic:'native_instantaneous'}]).title).toContain('mixed');
});
it.each([{precipPct:0,precipSumIn:0},{precipPct:null,precipSumIn:0},{precipPct:0,precipSumIn:null}])
 ('hides known zero precipitation without replacing it with unavailable: %j',row=>{
 expect(forecastPrecipitation(row)).toMatchObject({visible:false,unavailable:false,text:''});
});
it('preserves positive probabilities and genuine unavailable state while suppressing sub-0.01-inch amounts',()=>{
 expect(forecastPrecipitation({precipPct:15,precipSumIn:0})).toMatchObject({visible:true,probability:'15%',amount:null});
 expect(forecastPrecipitation({precipPct:0,precipSumIn:0.0001})).toMatchObject({visible:false,probability:null,amount:null});
 expect(forecastPrecipitation({precipPct:null,precipSumIn:0.009999})).toMatchObject({visible:false,amount:null});
 expect(forecastPrecipitation({precipPct:null,precipSumIn:0.01})).toMatchObject({visible:true,amount:'0.01″'});
 expect(forecastPrecipitation({precipPct:0.01,precipSumIn:0})).toMatchObject({visible:true,probability:'<1%'});
 expect(forecastPrecipitation({precipPct:null,precipSumIn:null})).toMatchObject({visible:true,unavailable:true});
});
it('does not show a precipitation axis for all-zero values but preserves original data',()=>{
 const metric=precipitationMetric([{precipPct:0},{precipPct:0}]);
 expect(metric.hasValues).toBe(false);expect(metric.values).toEqual([0,0]);
 const traces=precipitationMetric([{precipPct:null,precipIn:0.0001}]);
 expect(traces.hasValues).toBe(false);expect(traces.values).toEqual([0.0001]);expect(traces.displayValues).toEqual([null]);
});

it('adds wind badges at display thresholds without replacing sky, night or hazard icons',()=>{
 for(const [windMph,level] of [[null,null],[-1,null],[14.99,null],[15,'breezy'],[19.99,'breezy'],[20,'windy'],[35,'windy']]){
  const condition=forecastCondition({cloudPct:1,isDay:true,windMph});
  expect(condition.icon).toBe('mdi:weather-sunny');expect(condition.wind?.level??null).toBe(level);
 }
 expect(forecastCondition({cloudPct:1,isDay:false,windMph:25}).icon).toBe('mdi:weather-night');
 const storm=forecastCondition({weatherCode:95,windMph:25});
 expect(storm.icon).toBe('mdi:weather-lightning');expect(storm.wind.level).toBe('windy');
 const day=forecastCondition({cloudPct:1,isDay:true,hours:[{windMph:3},{windMph:21}]});
 expect(day.wind.label).toBe('Windy forecast periods');expect(day.label).toContain('Windy forecast periods');
});
