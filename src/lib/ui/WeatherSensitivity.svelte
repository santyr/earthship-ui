<script>
  import { presentationScope } from '../presentation/state.js';
  const presentation = presentationScope('weather-sensitivity');
  let hour = $state(24);
  const view = $derived($presentation.snapshot?.data);
  const selected = $derived(view?.hours[hour]);
</script>
<section class="weather-sensitivity" aria-label="Weather sensitivity">
  <details>
    <summary>Weather sensitivity</summary>
    {#if view && selected}
      <p>{view.intervalLabel}</p>
      <p>{view.scopeLabel}</p>
      <p class="state">{view.stateLabel}</p>
      <div class="table-wrap">
        <table>
          <caption>{selected.captionLabel}</caption>
          <thead><tr><th scope="col">Weather case</th><th scope="col">PV potential</th><th scope="col">Nominal SoC minimum</th><th scope="col">Room air</th><th scope="col">North mass</th></tr></thead>
          <tbody>{#each selected.rows as row}
            <tr><th scope="row">{row.name}</th><td>{row.pvLabel}</td><td>{row.minimumSocLabel}</td><td>{row.airLabel}</td><td>{row.massLabel}</td></tr>
          {/each}</tbody>
        </table>
      </div>
      <label>Forecast hour <input aria-label="Sensitivity forecast hour" type="range" min="1" max={view.maxHour} step="1" bind:value={hour} /> {selected.hour}</label>
    {:else}<p>Weather sensitivity unavailable</p>{/if}
  </details>
</section>
<style>
  .weather-sensitivity{border:1px solid #30363d;border-radius:12px;padding:16px;background:#161b22;color:#e6edf3;margin-top:16px;min-width:0}
  summary{cursor:pointer;font-weight:600;font-size:1rem}p{font-size:.875rem;line-height:1.5;color:#abb6c2}p.state{font-variant-numeric:tabular-nums}
  .table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:.85rem;font-variant-numeric:tabular-nums}caption{text-align:left;color:#abb6c2;margin:12px 0}th,td{padding:12px 8px;text-align:right;border-bottom:1px solid #30363d}th:first-child{text-align:left}thead th{color:#abb6c2;font-weight:500}label{display:flex;align-items:center;gap:12px;margin-top:16px;font-size:.875rem}input{flex:1;max-width:460px}summary:focus-visible,input:focus-visible{outline:2px solid #38bdf8;outline-offset:4px}
</style>
