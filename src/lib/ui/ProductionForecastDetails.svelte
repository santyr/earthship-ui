<script>
  let { presentation = null } = $props();
  let selected = $state('');
  const targets = $derived(presentation?.targets ?? []);
  const target = $derived(targets.find(target => target.at === selected) ?? targets[0] ?? null);
</script>

<div class="production-forecast-details">
  {#if target}
    <p><strong>Active production forecast · experimental</strong></p>
    <label>Forecast hour
      <select aria-label="Production forecast hour" value={target.at} onchange={event => selected = event.currentTarget.value}>
        {#each targets as option (option.at)}<option value={option.at}>{option.label}</option>{/each}
      </select>
    </label>
    {#each target.rows as row}
      {#each row.paragraphs as text}<p>{text}</p>{/each}
      {#if row.source}<p class="source" title={row.source.title}>{row.source.text}</p>{/if}
    {/each}
    <p>Local interval coverage is unverified. Each range describes one target; it is not a daily or trajectory probability.</p>
    <p class="source">{presentation.sourceLabel}</p>
  {:else}<p role="status">Production ranges unavailable for the current forecast.</p>{/if}
</div>

<style>
  .production-forecast-details {max-height:12rem;overflow:auto;overscroll-behavior:contain;padding:0 .3rem .4rem;font-size:.73rem;color:#cbd5e1;line-height:1.4;}
  p {margin:.3rem 0;}.source {color:#94a3b8;}
  label {display:flex;flex-wrap:wrap;align-items:center;gap:.35rem;}
  select {max-width:100%;min-height:2.75rem;border:1px solid #475569;border-radius:.25rem;background:#17202c;color:#e5e7eb;padding:.2rem;}
  select:focus-visible {outline:2px solid #a78bfa;outline-offset:1px;}
</style>
