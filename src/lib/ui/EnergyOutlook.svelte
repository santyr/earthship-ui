<script>
  let {report=null}=$props();
  const labels={actual_critical:'Critical measured battery reserve',cutoff_risk:'Cutoff risk',conserve:'Conserve',plan_ahead:'Plan ahead',on_track:'On track',unavailable:'Outlook unavailable'};
  const value=$derived(report?.outlook);
  const status=$derived(value?.status??'unavailable');
  const at=v=>v?new Intl.DateTimeFormat('en-US',{timeZone:'America/Denver',weekday:'short',hour:'numeric',minute:'2-digit'}).format(Date.parse(v)):'Unknown';
</script>
<div class="energy-outlook" data-status={status} aria-label="Forecast energy outlook">
  <strong><span aria-hidden="true">{status==='cutoff_risk'||status==='actual_critical'?'⚠':status==='unavailable'?'○':'●'}</span> {labels[status]??labels.unavailable}</strong>
  {#if value?.minimum_soc_pct!==null&&value?.minimum_soc_pct!==undefined}<span>Minimum {value.minimum_soc_pct.toFixed(1)}% · {at(value.minimum_at)}</span>{/if}
  <details><summary>Forecast basis</summary><p>Conditional nominal storage under the selected baseline. The 10% operating cutoff and fresh measured warnings remain separate from this forecast. Charge phase and completion are not qualified in this shared issue.</p>{#if value?.first_cutoff_at}<p>First forecast target at or below cutoff: {at(value.first_cutoff_at)}.</p>{/if}</details>
</div>
<style>
.energy-outlook{display:flex;gap:.25rem .6rem;flex-wrap:wrap;font-size:.68rem;color:#9caec5;margin-top:.25rem;min-width:0}.energy-outlook strong{font-weight:600}.energy-outlook[data-status="cutoff_risk"],.energy-outlook[data-status="actual_critical"]{color:#f87171}.energy-outlook[data-status="conserve"]{color:#fb923c}.energy-outlook[data-status="plan_ahead"]{color:#fbbf24}.energy-outlook[data-status="on_track"]{color:#4ade80}details{min-width:0}summary{cursor:pointer}p{margin:.3rem 0;max-width:36rem;color:#abb9cb}
</style>
