<script>
 import { presentationScope } from '../presentation/state.js';
 const presentation = presentationScope('household-advice');
 let {scope=null,header=false,tiny=false,compact=false}=$props();
 const id=$props.id();
 const advice=$derived($presentation.snapshot?.data?.sharedAdvice?.[scope ?? 'all']);
 const text=$derived(advice?.text||'Awaiting fresh evidence');
</script>
<button class="household-advice" class:header class:tiny class:compact popovertarget={id}>{text}</button>
<div id={id} popover="auto" class="household-advice-details">
 <p>{text}</p>
 {#if advice?.available}<p>{advice.reasonsLabel}</p><p>{advice.scenarioLabel}</p>{:else}<p>Current shared advice is unavailable.</p>{/if}
 <button popovertarget={id} popovertargetaction="hide">Close details</button>
</div>
<style>
.household-advice{font:inherit;font-size:.75rem;color:#b8cef1;background:transparent;border:1px solid #334155;border-radius:.3rem;padding:.25rem .45rem;max-width:100%;white-space:normal;text-align:left}.header{border:0;padding:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tiny,.compact{font-size:.68rem}.household-advice-details{background:#142031;color:#d3dbe8;border:1px solid #334155;border-radius:.5rem;max-width:min(30rem,90vw);padding:1rem;font-size:.8rem;overflow-wrap:anywhere}
</style>
