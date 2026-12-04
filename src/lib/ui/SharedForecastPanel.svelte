<script>
 import { presentationScope } from '../presentation/state.js';
 let {domain='weather'}=$props();
 const presentation = presentationScope('shared-forecast-panels');
 const panel = $derived($presentation.snapshot?.data?.panels?.[domain]);
</script>
<section data-bundle-id={panel?.bundleId} class="shared-forecast" aria-label={`Shared ${domain} forecast`}>
 <div class="heading"><strong>Shared {domain} forecast</strong>{#if panel?.issueLabel}<span>{panel.issueLabel}</span>{/if}</div>
 {#if !panel}<p>Forecast unavailable</p>{/if}
 {#each panel?.rows ?? [] as row}
  <div class="product"><span>{row.label}</span>
   {#if row.available}<div class="targets">{#each row.points as p}<div><small>{p.timeLabel}</small><b>{p.valueLabel}</b></div>{/each}</div>
   {:else}<span>Unavailable for this issue</span>{/if}
  </div>
 {/each}
 {#if domain==='energy'}
  <details><summary>Battery and demand forecast accuracy</summary>
   {#if panel?.performance}
    <p>Mean absolute errors for scored cohort {panel.performance.cohortLabel}. Updated {panel.performance.generated_at}.</p>
    {#if panel.performance.first_issue && panel.performance.last_issue}
     <p>Forecasts issued {panel.performance.first_issue}–{panel.performance.last_issue}.</p>
    {/if}
    {#each panel.performance.rows as row}
     <p><strong>{row.hourLabel}</strong> · Demand (kWh): learned {row.learnedLabel}, current {row.currentLabel}. Samples {row.loadSamples}.</p>
     <p>Battery (percentage points): calibrated PV {row.socValues[0]}, raw PV {row.socValues[1]}, hold {row.socValues[2]}. Samples {row.socSamples}.</p>
    {/each}
    <p>Samples show scored / mature forecasts. Parentheses show current-demand samples. A dash means unavailable.</p>
   {:else}<p>Forecast accuracy unavailable.</p>{/if}
  </details>
 {/if}
 {#if domain==='thermal'}<p>Mass is a model state. Shade and ventilation effects remain unqualified.</p>{/if}
</section>
<style>
.shared-forecast{min-width:0;padding:.6rem .8rem;color:#abb9cb;background:#11161e;border:1px solid #1d2939;border-radius:.55rem;font-size:.7rem}.heading{display:flex;gap:.4rem;flex-wrap:wrap;margin-bottom:.5rem}.heading strong{text-transform:capitalize;color:#d3dbe8}.product{display:flex;gap:.5rem;align-items:center;margin:.4rem 0;min-width:0}.product>span:first-child{flex:0 0 6rem}.targets{display:flex;gap:.7rem;overflow-x:auto;min-width:0;flex:1}.targets>div{min-width:4.2rem;display:flex;flex-direction:column;gap:.2rem}.targets small{white-space:nowrap}.targets b{color:#d3dbe8;font-weight:500;white-space:nowrap}p{margin:.5rem 0 0;font-size:.65rem}
</style>
