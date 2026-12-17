<script>
  let { presentation = null } = $props();
  let selectedAt = $state('');
  const available = $derived(presentation?.hours ?? []);
  const selected = $derived(available.find(hour => hour.at === selectedAt) ?? available[0] ?? null);
</script>

{#if selected}
  <details class="atmosphere-context">
    <summary>Forecast atmosphere · raw diagnostic</summary>
    <div class="atmosphere-body">
      <label class="hour-picker">Forecast hour
        <select aria-label="Atmospheric forecast hour" value={selected.at} onchange={event => selectedAt = event.currentTarget.value}>
          {#each available as hour (hour.at)}<option value={hour.at}>{hour.label}</option>{/each}
        </select>
      </label>
      <div class="quantities">{#each selected.quantities as text}<span>{text}</span>{/each}</div>
      <p>Diagnostic RH from forecast mean temperature and dew point, not ensemble mean RH. Scalar speed and mean vector are distinct; neither is a gust. Cloud layers overlap.</p>
      <p class:moisture-comparison={selected.moistureQualified}>{selected.moistureText}</p>
      <p>Current temperature model does not use these added fields. Surface condensation not assessed.</p>
      {#each selected.sources as source (source.id)}<p class="source" title={source.title}>{source.text}</p>{/each}
      {#if presentation.scanNote}<p>{presentation.scanNote}</p>{/if}
      {#if presentation.withheldNote}<p>{presentation.withheldNote}</p>{/if}
    </div>
  </details>
{/if}

<style>
  .atmosphere-context { text-align:left; color:#cbd5e1; margin:.15rem 0; border-top:1px solid #273244; font-size:.73rem; }
  summary { cursor:pointer; min-height:2.25rem; align-content:center; color:#93c5fd; }
  summary:focus-visible, select:focus-visible { outline:2px solid #a78bfa; outline-offset:1px; }
  .atmosphere-body { max-height:10rem; overflow:auto; padding:0 .25rem .3rem; }
  .hour-picker { display:flex; align-items:center; gap:.6rem; margin-bottom:.3rem; }
  select { background:#17202c; color:#e5e7eb; border:1px solid #475569; border-radius:.25rem; min-height:2rem; }
  .quantities { display:flex; flex-wrap:wrap; gap:.25rem 1rem; font-variant-numeric:tabular-nums; }
  p { margin:.25rem 0; line-height:1.35; }
  .source { color:#94a3b8; font-size:.69rem; }
  .moisture-comparison { color:#bfdbfe; }
</style>
