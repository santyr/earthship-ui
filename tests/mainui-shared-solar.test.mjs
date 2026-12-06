import test from 'node:test';
import assert from 'node:assert/strict';
import {buildSharedSolarView} from '../scripts/mainui-shared-solar.mjs';
const url='/static/household-shared-forecast.html';
const card=item=>({component:'oh-grid-col',config:{},slots:{default:[{component:'oh-label-card',config:{item,action:'analyzer',actionAnalyzerItems:[item]}}]}});
function fixture(){return {uid:'page_a7cb064d99',slots:{default:[{component:'oh-grid-row',config:{},slots:{default:[card('BMS_Capacity_Remaining_Ah'),card('BMS_Charge_Cycles'),card('Predicted_PV_Today_kWh'),card('Predicted_SoC_Trough_Tomorrow')]}}]}}}
test('replaces only forecast columns with one shared frame and preserves diagnostics',()=>{
 const original=fixture(),before=structuredClone(original),result=buildSharedSolarView(original,{summaryUrl:url});
 assert.deepEqual(original,before);
 assert.deepEqual(result.component.slots.default[0].slots.default,before.slots.default[0].slots.default.slice(0,2));
 const frame=result.component.slots.default[1].slots.default[0].slots.default[0];
 assert.equal(frame.component,'oh-webframe-card');assert.equal(frame.config.src,url);assert.equal(result.sharedFrames,1);
 assert.ok(!JSON.stringify(result.component).includes('Predicted_'));assert.ok(!JSON.stringify(frame).includes('action'));
});
test('refuses unexpected consumer, layout and unqualified URL shape',()=>{
 for(const bad of ['javascript:alert(1)','http://user:password@ui.example/#/shared-summary','http://ui.example/#/energy','http://ui.example/?token=private#/shared-summary']) assert.throws(()=>buildSharedSolarView(fixture(),{summaryUrl:bad}));
 assert.throws(()=>buildSharedSolarView({...fixture(),uid:'other'},{summaryUrl:url}));
 const missing=fixture();missing.slots.default[0].slots.default.pop();assert.throws(()=>buildSharedSolarView(missing,{summaryUrl:url}));
 const extra=fixture();extra.slots.default[0].slots.default[2].slots.default.push({component:'oh-toggle',config:{item:'Protected'}});assert.throws(()=>buildSharedSolarView(extra,{summaryUrl:url}));
});

test('keeps the retired shared forecast wrapper out of the openHAB package', async () => {
 const { access } = await import('node:fs/promises');
 await assert.rejects(access(new URL('../openhab/file-config/html/household-shared-forecast.html', import.meta.url)), { code: 'ENOENT' });
});
