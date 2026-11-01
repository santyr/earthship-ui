import test from 'node:test';
import assert from 'node:assert/strict';
import {buildSharedEarthshipView} from '../scripts/mainui-shared-earthship.mjs';
const col = config => ({component:'oh-grid-col',config:{},slots:{default:[{component:'oh-label-card',config}]}});
const fixture = () => ({uid:'earthship',slots:{default:[{component:'oh-block',config:{title:'Passive Thermal Loop'},slots:{default:[{component:'oh-grid-row'}, {component:'oh-grid-row'}, {component:'oh-grid-row',slots:{default:[col({item:'measured'}),col({action:'analyzer',title:'Free Cooling',item:'AmbientWeatherWS2902A_IndoorSensor_Temperature'}),col({action:'analyzer',title:'Thermal Advisory',item:'Thermal_Advisory'})]}}]}},{component:'oh-block',config:{title:'Controls'},slots:{default:[{component:'oh-button',config:{action:'command',actionItem:'ExistingPump'}}]}}]}});
test('removes competing advice while preserving measurements and protected controls',()=>{
 const original=fixture(),before=structuredClone(original),result=buildSharedEarthshipView(original).component;
 assert.deepEqual(original,before);
 assert.deepEqual(result.slots.default[1],original.slots.default[1]);
 assert.deepEqual(result.slots.default[0].slots.default[2].slots.default[0],original.slots.default[0].slots.default[2].slots.default[0]);
 assert.doesNotMatch(JSON.stringify(result),/Thermal_Advisory|Open vents/);
 assert.equal(result.slots.default[0].slots.default[3].slots.default[0].slots.default[0].component,'oh-webframe-card');
});
test('unknown layout or embedded controls are refused',()=>{
 for(const mutate of [v=>v.uid='other',v=>v.slots.default[0].slots.default[2].slots.default[1].slots.default[0].config.action='command',v=>v.slots.default[0].slots.default[2].slots.default.push(col({})),v=>v.slots.default[0].slots.default[2].slots.default[2].slots.default.push({component:'oh-button'}),v=>v.slots.default[0].slots.default[2].slots.default[1].slots.default[0].slots={default:[{component:'oh-button'}]}]){const v=fixture();mutate(v);assert.throws(()=>buildSharedEarthshipView(v));}
});

test('difference preserves signed Fahrenheit measurements and rejects unavailable/malformed units',()=>{
 const expression=buildSharedEarthshipView(fixture()).component.slots.default[0].slots.default[2].slots.default[1].slots.default[0].config.label.slice(1);
 const evaluate=Function('items','return ('+expression+')');
 for(const [inside,outside,expected] of [['72.5 °F','42.2 °F','30.3 °F inside minus outside'],['72 °F','42 °F','30.0 °F inside minus outside'],['42','72','-30.0 °F inside minus outside'],['0','0','0.0 °F inside minus outside'],['NULL','42','Unavailable'],['UNDEF','42','Unavailable'],['bad','42','Unavailable'],['','42','Unavailable'],['20 °C','42','Unavailable'],['Infinity','42','Unavailable']]) assert.equal(evaluate({AmbientWeatherWS2902A_IndoorSensor_Temperature:{state:inside},AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature:{state:outside}}),expected);
});
