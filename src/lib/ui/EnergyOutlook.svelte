<script>
  let {presentation=null}=$props();
  const value=$derived(presentation ?? {status:'unavailable',label:'Outlook unavailable',glyph:'○'});
</script>
<div class="energy-outlook" data-status={value.status} aria-label="Forecast energy outlook">
  <strong><span aria-hidden="true">{value.glyph}</span> {value.label}</strong>
  {#if value.cutoffLabel}<span>{value.cutoffLabel}</span>{/if}
  {#if value.minimumLabel}<span>{value.minimumLabel}</span>{/if}
  <details><summary>Forecast basis</summary><p>Conditional nominal storage under the selected baseline. The 10% operating cutoff and fresh measured warnings remain separate from this forecast. Charge phase and completion are not qualified in this shared issue.</p></details>
</div>
<style>
.energy-outlook{display:flex;gap:.25rem .6rem;flex-wrap:wrap;font-size:.68rem;color:#9caec5;margin-top:.25rem;min-width:0}.energy-outlook strong{font-weight:600}.energy-outlook[data-status="cutoff_risk"],.energy-outlook[data-status="actual_critical"]{color:#f87171}.energy-outlook[data-status="conserve"]{color:#fb923c}.energy-outlook[data-status="plan_ahead"]{color:#fbbf24}.energy-outlook[data-status="on_track"]{color:#4ade80}details{min-width:0}summary{cursor:pointer}p{margin:.3rem 0;max-width:36rem;color:#abb9cb}
</style>
