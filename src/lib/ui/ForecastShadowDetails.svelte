<script>
  let { presentation = null } = $props();
  let selected = $state('');
  const intervals = $derived(presentation?.intervals ?? []);
  const interval = $derived(intervals.find(row => row.id === selected) ?? intervals[0] ?? null);
</script>

<div class="forecast-shadow-body">
  <p>Local experimental estimates; local coverage not yet verified.</p>
  {#if interval}
    <label>Rain target interval
      <select aria-label="Rain comparison interval" value={interval.id} onchange={event => selected = event.currentTarget.value}>
        {#each intervals as row (row.id)}<option value={row.id}>{row.label}</option>{/each}
      </select>
    </label>
    <p class="target">{interval.target}</p>
    {#if interval.means.length}
      <strong>Raw rain interval means</strong>
      <dl>{#each interval.means as value}<div><dt>{value.label}</dt><dd>{value.value}</dd></div>{/each}</dl>
    {/if}
    {#if interval.local}<p>{interval.local}</p>{/if}
    <p>No supported local rain probability. Event definition and probability qualification remain unavailable for this display.</p>
    <p>Training-only climatology: unavailable for a qualified wet-event comparison.</p>
    <p class="source">{interval.source}</p>
  {:else}<p role="status">Rain interval comparison unavailable</p>{/if}
  {#if presentation?.marginalReady}
    <strong>Local marginal comparisons · experimental</strong>
    {#each presentation.marginals as row (row.id)}<p>{row.raw}</p>{#each row.local as text}<p>{text}</p>{/each}{/each}
    <p>Marginal ranges describe individual targets. Interval rain and household trajectory probabilities remain separate products.</p>
  {:else}<p>Local marginal comparison unavailable</p>{/if}
</div>

<style>
  .forecast-shadow-body {max-height:12rem;overflow:auto;overscroll-behavior:contain;padding:0 .3rem .4rem;font-size:.73rem;color:#cbd5e1;line-height:1.4;}
  p {margin:.3rem 0;}.source {color:#94a3b8;}.target {color:#bfdbfe;}
  label {display:flex;flex-wrap:wrap;align-items:center;gap:.35rem;}
  select {max-width:100%;min-height:2.75rem;border:1px solid #475569;border-radius:.25rem;background:#17202c;color:#e5e7eb;padding:.2rem;}
  select:focus-visible {outline:2px solid #a78bfa;outline-offset:1px;}
  dl {margin:.2rem 0;display:flex;flex-wrap:wrap;gap:.25rem 1rem;}dl div {display:flex;gap:.4rem;}dd {margin:0;font-variant-numeric:tabular-nums;}
</style>
