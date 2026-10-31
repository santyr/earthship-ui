<script>
 import {operationalHouseholdState,householdStateClock} from '../household/stateMode.js';
 import {selectForecastProduct} from '../household/state.js';
 let {domain='weather'}=$props();
 const definitions={weather:[['outdoor_temperature','Outdoor','°F'],['solar_radiation','Solar forcing','W/m²']],thermal:[['air_temperature','Room air','°F'],['mass_temperature','Mass proxy','°F']],energy:[['reported_soc','Nominal SoC','%'],['potential_pv','Array potential','kWh']]};
 const products=$derived((definitions[domain]??[]).map(([target,label,unit])=>({label,unit,product:selectForecastProduct($operationalHouseholdState,{product:target,nowMs:$householdStateClock})})));
 const issue=$derived($operationalHouseholdState?.forecast?.origin);
 const at=v=>new Intl.DateTimeFormat('en-US',{timeZone:'America/Denver',weekday:'short',hour:'numeric'}).format(Date.parse(v));
 const intervalAt=v=>new Intl.DateTimeFormat('en-US',{timeZone:'America/Denver',hour:'numeric',minute:'2-digit'}).format(Date.parse(v));
 const sample=p=>p.intervals.filter((r,i)=>(Date.parse(r.end)-Date.parse(p.origin))%10800000===0).slice(0,8);
</script>
<section data-bundle-id={$operationalHouseholdState?.forecast?.bundle_id} class="shared-forecast" aria-label={`Shared ${domain} forecast`}>
 <div class="heading"><strong>Shared {domain} forecast</strong>{#if issue}<span>Issued {at(issue)} · baseline · conditional</span>{/if}</div>
 {#each products as row}
  <div class="product"><span>{row.label}</span>
   {#if row.product}<div class="targets">{#each sample(row.product) as p}<div><small>{row.product.temporal_kind==='interval_total'?`${intervalAt(p.start)}–${intervalAt(p.end)}`:at(p.end)}</small><b>{p.value.toFixed(1)} {row.unit}</b></div>{/each}</div>
   {:else}<span>Unavailable for this issue</span>{/if}
  </div>
 {/each}
 {#if domain==='thermal'}<p>Mass is a model state. Shade and ventilation effects remain unqualified.</p>{/if}
</section>
<style>
.shared-forecast{min-width:0;padding:.6rem .8rem;color:#abb9cb;background:#11161e;border:1px solid #1d2939;border-radius:.55rem;font-size:.7rem}.heading{display:flex;gap:.4rem;flex-wrap:wrap;margin-bottom:.5rem}.heading strong{text-transform:capitalize;color:#d3dbe8}.product{display:flex;gap:.5rem;align-items:center;margin:.4rem 0;min-width:0}.product>span:first-child{flex:0 0 6rem}.targets{display:flex;gap:.7rem;overflow-x:auto;min-width:0;flex:1}.targets>div{min-width:4.2rem;display:flex;flex-direction:column;gap:.2rem}.targets small{white-space:nowrap}.targets b{color:#d3dbe8;font-weight:500;white-space:nowrap}p{margin:.5rem 0 0;font-size:.65rem}
</style>
