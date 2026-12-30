<script>
 import { presentationScope } from '../presentation/state.js';
 let {prepared,scope=null,header=false,tiny=false,compact=false}=$props();
 const idle = { subscribe(listener) { listener({ connection:'idle', snapshot:null }); return () => {}; } };
 const summary = presentationScope('household-advice-header');
 const details = presentationScope('household-advice');
 let opened = $state(false);
 let detailSnapshot = $state(null);
 const summaryView = $derived(header ? summary : idle);
 const useSummary = $derived(header && $summaryView.connection !== 'unsupported');
 $effect(() => {
  // A parent snapshot owns this view, including its explicit unavailable (null) state.
  if (prepared !== undefined || (useSummary && !opened)) { detailSnapshot = null; return; }
  return details.subscribe(value => { detailSnapshot = value.snapshot; });
 });
 const id=$props.id();
 const advice=$derived(prepared !== undefined ? prepared : detailSnapshot?.data?.sharedAdvice?.[scope ?? 'all']);
 const text=$derived((useSummary ? $summaryView.snapshot?.data?.text : advice?.text) || 'Awaiting fresh evidence');
</script>
<button class="household-advice" class:header class:tiny class:compact popovertarget={id}>{text}</button>
<div id={id} popover="auto" class="household-advice-details" ontoggle={event => { opened = event.newState === 'open'; }}>
 {#if !header || opened}
  <p>{advice?.text ?? text}</p>
  {#if advice?.available}<p>{advice.reasonsLabel}</p><p>{advice.scenarioLabel}</p>{:else}<p>Current shared advice is unavailable.</p>{/if}
  {#if advice?.comparison}
   <section aria-label="Comparison with the usual routine">
    <strong>{advice.comparison.label}</strong>
    <p>{advice.comparison.window}</p>
    <p>Usual routine · {advice.comparison.baseline}</p>
    {#if advice.comparison.alternative}<p>{advice.comparison.alternative}</p>{/if}
    <p>{advice.comparison.reason}</p>
    <p>{advice.comparison.review}</p>
   </section>
  {/if}
 {/if}
 <button popovertarget={id} popovertargetaction="hide">Close details</button>
</div>
<style>
.household-advice{font:inherit;font-size:.75rem;color:#b8cef1;background:transparent;border:1px solid #334155;border-radius:.3rem;padding:.25rem .45rem;max-width:100%;white-space:normal;text-align:left}.header{border:0;padding:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tiny,.compact{font-size:.68rem}.household-advice-details{background:#142031;color:#d3dbe8;border:1px solid #334155;border-radius:.5rem;max-width:min(30rem,90vw);padding:1rem;font-size:.8rem;overflow-wrap:anywhere}
.household-advice-details { inset: 3rem 1rem auto auto; margin: 0; max-height: calc(100dvh - 4rem); overflow: auto; }
section { margin-block: .9rem; padding-top: .8rem; border-top: 1px solid #41506b; line-height: 1.45 }
section p { margin: .4rem 0 }
</style>
