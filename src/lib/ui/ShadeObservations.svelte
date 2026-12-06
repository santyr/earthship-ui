<script>
 import { presentationScope } from '../presentation/state.js';
 const presentation = presentationScope('shade-observations');
 const rows = $derived($presentation.snapshot?.data?.rows ?? []);
</script>
<details class="observations"><summary>Actual shade position and movement observations</summary>
 {#if !rows.length}<p>No commissioned position observations. Preview positions remain rehearsal values.</p>
 {:else}{#each rows as row (row.id)}<p><strong>{row.title}</strong> {row.description}</p>{/each}{/if}
 <p>Observed position does not establish why a shade moved or verify its thermal benefit.</p>
</details>
<style>.observations{font-size:.62rem;color:#bbccdd;max-height:7rem;overflow:auto}summary{cursor:pointer}p{margin:.3rem 0}</style>
