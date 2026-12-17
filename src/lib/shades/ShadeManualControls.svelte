<script>
  import { onDestroy } from 'svelte';
  import { presentationScope } from '../presentation/state.js';
  import { createManualShadeTransport } from './manualTransport.js';
  const screen = presentationScope('shades');
  const manual = createManualShadeTransport();
  const targets = $derived($screen.snapshot?.data?.manualTargets ?? []);
  const context = $derived(JSON.stringify(targets));
  let dialog;
  let targetId = $state('');
  let openPercent = $state();
  let percentInput = $state();
  let percentValid = $state(false);
  let dialogContext = '';
  const target = $derived(targets.find(row => row.id === targetId));
  const sending = $derived($manual.busy);
  const inFlightCommand = $derived($manual.command);
  const resultMessage = $derived($manual.snapshot?.data?.summary ?? $manual.message);
  const displayedRows = $derived($manual.snapshot?.data?.rows ?? []);
  // Native form validity uses server-prepared constraints. The request owner
  // remains authoritative for submitted values and commissioned capabilities.
  $effect(() => { openPercent; target?.percentageInput; percentValid = Boolean(target?.percentage && target?.percentageInput && percentInput?.validity.valid); });
  const supports = command => target?.operations.includes(command) ?? false;
  function cancel() { manual.reset(); dialog?.close(); }
  $effect(() => { if (context !== dialogContext) cancel(); });
  onDestroy(() => { manual.close(); dialog?.close(); });
  function open() {
    if (!targets.length || sending) return;
    targetId = targets.find(row => row.individual)?.id ?? targets[0].id;
    openPercent = undefined; manual.reset(); dialogContext = context;
    dialog.showModal();
  }
  function send(command) { if (target && dialogContext === context) void manual.submit(target, command); }
</script>

{#if targets.length}
  <button type="button" class="manual-launch" onclick={open}>Manual control</button>
{/if}
<dialog bind:this={dialog} class="manual-dialog" aria-labelledby="shade-manual-title" oncancel={cancel}>
  <h2 id="shade-manual-title">Manual shade request</h2>
  <p>Only commissioned, individually released shades are included. Automatic actuation remains disabled. 100% open, 0% closed.</p>
  <label for="shade-manual-target">Shades to control</label>
  <select id="shade-manual-target" bind:value={targetId} disabled={sending}>
    {#each targets as choice (choice.id)}<option value={choice.id}>{choice.label}</option>{/each}
  </select>
  <p class="members">{target?.countLabel ?? 'Unavailable'}</p>
  <div class="operations">
    <button type="button" disabled={sending || !supports('UP')} onclick={()=>send('UP')}>Open</button>
    <button type="button" disabled={sending || !supports('DOWN')} onclick={()=>send('DOWN')}>Close</button>
    <button type="button" disabled={(sending && inFlightCommand==='STOP') || !supports('STOP')} onclick={()=>send('STOP')}>Stop</button>
  </div>
  <label for="shade-manual-percent">Percent open</label>
  <input id="shade-manual-percent" type="number" min={target?.percentageInput?.min} max={target?.percentageInput?.max} step={target?.percentageInput?.step} required={target?.percentageInput?.required ?? false} inputmode="numeric" bind:value={openPercent} bind:this={percentInput} disabled={sending || !target?.percentage} />
  <button type="button" class="percent-submit" disabled={sending || !percentValid} onclick={()=>send({openPercent})}>Request percentage</button>
  {#if resultMessage}<p role="status" class="result">{resultMessage}</p>{/if}
  {#if displayedRows.length}<ul aria-label="Per-shade request results">{#each displayedRows as row}<li>Shade {row.slot}: {row.label}</li>{/each}</ul>{/if}
  <div class="footer"><button type="button" onclick={cancel}>Cancel</button></div>
</dialog>

<style>
 .manual-launch { margin-top:.3rem; min-height:44px; border:1px solid #98bbcc; border-radius:.3rem; background:#4c7184; color:white; padding:.35rem .65rem; cursor:pointer; font:inherit; }
 .manual-dialog { width:min(420px,calc(100vw - 40px)); max-height:calc(100dvh - 40px); overflow:auto; box-sizing:border-box; border:1px solid #7798aa; border-radius:.5rem; background:#182632; color:#edf3f8; padding:1rem; }
 .manual-dialog::backdrop { background:rgb(0 0 0 / 65%); }
 h2 { margin:0 0 .5rem; font-size:1.1rem; } p,li { font-size:.82rem; line-height:1.4; color:#c4d2dd; }
 label { display:block; margin:.7rem 0 .3rem; font-size:.85rem; } select,input { width:100%; min-height:44px; box-sizing:border-box; background:#101b24; color:#edf3f8; border:1px solid #7798aa; border-radius:.3rem; padding:.4rem; font:inherit; }
 button { min-height:44px; border:1px solid #98bbcc; border-radius:.3rem; background:#4c7184; color:white; padding:.4rem .6rem; cursor:pointer; font:inherit; font-size:.85rem; }
 button:disabled { opacity:.5; cursor:not-allowed; } button:focus-visible,input:focus-visible,select:focus-visible { outline:2px solid #b6e9f0; outline-offset:2px; }
 .operations { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:.4rem; } .percent-submit { width:100%; margin-top:.5rem; } .footer { display:flex; justify-content:flex-end; margin-top:1rem; } .members { color:#9eafbc; } .result { border:1px solid #668495; padding:.5rem; border-radius:.3rem; }
</style>
