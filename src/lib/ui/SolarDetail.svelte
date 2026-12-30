<script>
  import { onMount } from 'svelte';
  import { presentationScope } from '../presentation/state.js';
  import PreparedSparkline from './PreparedSparkline.svelte';

  let { dismiss, showShades = false } = $props();
  const detail = presentationScope('solar-outlook');
  const view = $derived($detail.snapshot?.status === 'available' ? $detail.snapshot.data : null);
  const accents = ['#f1ba66', '#88d2ff', '#74dabb', '#e2b7f9'];
  let dialog;

  onMount(() => {
    dialog.showModal();
    return () => dialog.close();
  });
</script>

<dialog bind:this={dialog} aria-labelledby="solar-title" onclose={dismiss}>
  <header>
    <h2 id="solar-title">Solar outlook</h2>
    <button onclick={() => dialog.close()}>Close</button>
  </header>
  {#if view}
    <p class="when"><span>Issued {view.issue}</span> · <span>valid to {view.valid}</span> · conditional baseline</p>
    <p>{view.uncertainty} Shade positions are unknown. Heat gain is separate from the hallway forecast.</p>
    {#if view.shadeReview}
      {@const review = view.shadeReview}
      <details open={showShades} class="shade-review">
        <summary>{review.label}</summary>
        <p>{review.basis}</p>
        <p>{review.exposure}</p>
        <p>{review.reason}</p>
        <p>{review.limits} Recheck by {view.valid}.</p>
      </details>
    {/if}
    <dl>
      {#each view.metrics as metric}
        <div><dt>{metric[0]}</dt><dd>{metric[1]}</dd></div>
      {/each}
    </dl>
    {#if view.lines.length}
      <section class="plots" aria-label="First 24 hours from issue">
        {#each view.lines as row, i (row.label)}
          <figure>
            <figcaption>{row.label} <span>{row.range}</span></figcaption>
            <div class="plot" aria-hidden="true"><PreparedSparkline presentation={row.plot} color={accents[i]} /></div>
          </figure>
        {/each}
      </section>
    {/if}
    <p>Each plot covers the first 24 hours on its own scale. The battery plot also includes the starting charge
      and any recorded extremes between hours. Energy covers the preceding hour.
      Midnight totals start at issue and prorate a partial hour. Direct sun times bound the hours with beam radiation.</p>
    <details>
      <summary>Hourly projections</summary>
      <table>
        <caption>Local hour ending · a dash means unavailable</caption>
        <thead><tr><th scope="col">End</th>{#each view.columns as column}<th scope="col">{column.label}<br />{column.unit}</th>{/each}</tr></thead>
        <tbody>
          {#each view.rows as row}
            <tr><th scope="row">{row.at}</th>{#each row.values as value}<td>{value}</td>{/each}</tr>
          {/each}
        </tbody>
      </table>
    </details>
    <details>
      <summary>Yesterday’s morning forecast and what happened</summary>
      {#if view.previous}
        {@const report = view.previous}
        <p>{report.basis} Issued {report.issued} · expired {report.expired}. The comparison covers {report.window}.</p>
        <table>
          <caption>Checked {report.assessed} · the difference is forecast minus measured</caption>
          <thead><tr><th scope="col">Metric</th><th scope="col">Forecast</th><th scope="col">Measured</th><th scope="col">Difference</th></tr></thead>
          <tbody>
            {#each report.rows as item}
              <tr><th scope="row">{item.label}</th><td>{item.forecast}</td><td>{item.actual}</td><td>{item.error}</td></tr>
            {/each}
          </tbody>
        </table>
        <p>Changes in routine are unknown. These readings cannot tell us what a different choice would have achieved.</p>
      {:else}
        <p>No verified review of yesterday’s 9 AM forecast is available.</p>
      {/if}
    </details>
    <details>
      <summary>Forecast sources and coverage</summary>
      <p>Issue {view.reference} · sunlight {view.resource} · weather run {view.weatherRun}</p>
      <p>Uncertainty bands and charge completion are unverified. Covered-glass transmission, ventilation and storage losses are unknown.
        This view cannot operate equipment.</p>
      <table class="sources">
        <thead><tr><th scope="col">Series</th><th scope="col">Coverage</th><th scope="col">Model</th><th scope="col">Configuration</th></tr></thead>
        <tbody>
          {#each view.coverage as item}
            <tr><th scope="row">{item.label}</th><td>{item.coverage}</td><td>{item.model}</td><td>{item.configuration}</td></tr>
          {/each}
        </tbody>
      </table>
    </details>
  {:else}
    <p role="status">A current solar outlook is unavailable.</p>
  {/if}
</dialog>

<style>
  dialog {
    width: min(70rem, 94vw);
    max-height: 90vh;
    margin: auto;
    box-sizing: border-box;
    padding: 0 1.25rem 1rem;
    background: #0e1622;
    color: #e6edf3;
    border: 1px solid #395065;
    border-radius: 1rem;
    font-size: .9rem;
    font-variant-numeric: tabular-nums;
    overscroll-behavior: contain;
  }
  dialog::backdrop { background: #030609be; }
  header { position: sticky; top: 0; z-index: 1; background: #0e1622; display: flex; align-items: center; justify-content: space-between; padding: .6rem 0; }
  h2 { font-size: 1.25rem; margin: 0; }
  button, summary { cursor: pointer; color: #a5dcfa; min-height: 44px; }
  button { background: #162638; border-radius: .5rem; border: 1px solid #395065; padding: 0 .9rem; }
  summary { line-height: 44px; }
  p { color: #b0bfd2; line-height: 1.4; margin: .5rem 0 .8rem; }
  .when { color: #f6d99a; margin: 0; }
  .when span { white-space: nowrap; }
  dl, .plots { display: grid; gap: .75rem; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); }
  dt, figcaption, caption { font-size: .8rem; color: #afc2d7; }
  dd { margin: .25rem 0 0; }
  figure { margin: 0; min-width: 0; }
  .plots { margin: 1rem 0 .75rem; border-top: 1px solid #2b3949; padding-top: .75rem; }
  figcaption { display: flex; justify-content: space-between; gap: .25rem; }
  figcaption span { color: #e6edf3; }
  .plot { height: 3.5rem; margin-top: .4rem; }
  details { overflow: auto; border-top: 1px solid #2b3949; }
  .shade-review { border-bottom: 1px solid #2b3949; margin-bottom: .8rem; }
  table { width: 100%; font-size: .8rem; border-collapse: collapse; }
  td, th { padding: .4rem; border-bottom: 1px solid #263442; text-align: right; }
  th:first-child, caption { text-align: left; white-space: nowrap; }
  .sources { overflow-wrap: anywhere; }
  .sources td:nth-child(n+3) { text-align: left; font-family: monospace; }
</style>
