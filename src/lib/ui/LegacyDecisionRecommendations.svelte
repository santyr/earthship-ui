<script>
 import {legacyAdvicePresentation as advice} from '../household/legacyAdviceTransport.js';
 let {scope=null,tiny=false,compact=false,header=false}=$props();
 const detailsId=$props.id();
 let target=$state(''),declaredValue=$state('');
 let declarationControl=$state(),declarationValid=$state(false);
 const data=$derived($advice.snapshot?.data);
 const view=$derived(data?.views?.[scope??'all']);
 const visible=$derived((view?.visibleIds??[]).map(id=>data.cards[id]));
 const pending=$derived($advice.busy),notice=$derived($advice.notice);
 const targets=$derived(data?.targets??[]);
 const selected=$derived(targets.find(row=>row.id===target));
 $effect(()=>{declaredValue;selected?.input;declarationValid=Boolean(selected?.input&&declarationControl?.validity.valid);});
 const provisional=$derived(view?.provisional??[]);
 const summaryText=$derived(view?.summaryText??'Awaiting fresh evidence');
 async function feedback(rec,kind){await advice.submit({kind,recommendationId:rec.id,contract:rec.interactionContract});}
 async function undoFeedback(event){await advice.submit({kind:'undo',eventId:event.id,contract:event.interactionContract});}
 async function declare(){if(declarationValid)await advice.submit({kind:'declare',targetId:selected.id,contract:selected.interactionContract,value:declaredValue});}
</script>
{#snippet adviceBody()}
<section class="decisions" class:tiny={tiny&&!compact} aria-label="Household decision support">
 <div class="heading"><strong>{view?.heading??'Household advice'}</strong><span>Manual advice</span></div>
 {#if data?.basisLabel}<p class="basis">{data.basisLabel}</p>{/if}
 {#if data?.failureLabel}<p class="status" role="status">{data.failureLabel}</p>{/if}
 {#if !data?.available||data.expired||data.refreshFailed}<p class="status">{data?.statusLabel??'Current advice unavailable · awaiting a verified household issue.'}</p>
 {:else}
  <div class="cards">
   {#each visible as rec (rec.id)}
    <article aria-label={rec.action}>
     <strong class="action">{rec.action}</strong>
     <p class="when">{rec.whenLabel}</p>
     <p>{rec.reason}</p><p class="basis">{rec.basisLabel}</p>
     <button class="detail-button" type="button" popovertarget={`${detailsId}-${rec.id}`}>Baseline, alternatives and uncertainty</button>
     <div class="advice-details" popover="auto" id={`${detailsId}-${rec.id}`} aria-label="Advice details">
      <h3>{rec.action}</h3><p>{rec.reason}</p>
      {#if rec.requiredTargetsLabel}<p>{rec.requiredTargetsLabel}</p>{/if}
      <p>{rec.baselineLabel}</p>
      {#each rec.comparison as alternative}<p><strong>{alternative.alternative}:</strong> {alternative.outcomeLabel}</p>{/each}
      {#each rec.details as detail}<p>{detail}</p>{/each}
      <p>{rec.validityLabel}</p><p>{rec.reassessLabel}</p>
      <p>Feedback: {rec.feedbackLabel}. Observed position, user intent, and thermal benefit are distinct evidence.</p>
      {#if (tiny&&!compact)||header}<div class="feedback"><button disabled={pending} onclick={()=>feedback(rec,'acknowledge')}>Seen</button><button disabled={pending} onclick={()=>feedback(rec,'report_action_taken')}>Report action taken</button><button disabled={pending} onclick={()=>feedback(rec,'snooze')}>Snooze 30 min</button><button disabled={pending} onclick={()=>feedback(rec,'dismiss')}>Dismiss</button></div>{/if}
      <button type="button" popovertarget={`${detailsId}-${rec.id}`} popovertargetaction="hide">Close details</button>
     </div>
     {#if (!tiny||compact)&&!header}<div class="feedback"><button disabled={pending} onclick={()=>feedback(rec,'acknowledge')}>Seen</button><button disabled={pending} onclick={()=>feedback(rec,'report_action_taken')}>Report action taken</button><button disabled={pending} onclick={()=>feedback(rec,'snooze')}>Snooze 30 min</button><button disabled={pending} onclick={()=>feedback(rec,'dismiss')}>Dismiss</button></div>{/if}
    </article>
   {/each}
  </div>
  {#if view?.emptyLabel}<p class="status">{view.emptyLabel}</p>{/if}
  <details class="readiness"><summary>Decision evidence and human records</summary>
   {#each view?.domains??[] as row}<p><strong>{row.label}</strong> {row.detail}</p>{/each}
  </details>
 {/if}
 {#if provisional.length}
  <div class="provisional-comparisons" aria-label="Provisional suggestions">
   <p class="basis">{data?.provisionalIssueLabel}{view?.summaryExpired?' · stale':''}</p>
   {#each provisional as suggestion (suggestion.domain)}
    <article><strong>{suggestion.alternative}</strong>{#if suggestion.expired}<span class="expired-label"> · expired</span>{/if}<p>{suggestion.outcome}</p></article>
   {/each}
  </div>
 {/if}
 {#if data?.history?.length}<details class="history"><summary>Human feedback and observed targets</summary>
  {#each data.history as event (event.id)}<p>{event.label}{#if event.canUndo}<button disabled={pending} onclick={()=>undoFeedback(event)}>Undo feedback</button>{/if}</p>{/each}
 </details>{/if}
 {#if targets.length}<details><summary>Record an observed shade or window state</summary>
  <p>Operator declaration, valid for 30 minutes. Preview sliders and desired targets are separate.</p>
  <label>Target <select bind:value={target} onchange={()=>declaredValue=''}><option value="">Select a target</option>{#each targets as t}<option value={t.id}>{t.label}</option>{/each}</select></label>
  {#if selected?.inputKind==='percentage'}<label>Percent open <input type="number" min={selected.input?.min} max={selected.input?.max} step={selected.input?.step} required={selected.input?.required??false} bind:value={declaredValue} bind:this={declarationControl}/></label>
  {:else if target}<label>Observed state <select required={selected?.input?.required??false} bind:value={declaredValue} bind:this={declarationControl}><option value="">Select state</option>{#each selected?.input?.options??[] as option}<option value={option.value}>{option.label}</option>{/each}</select></label>{/if}
  <button disabled={pending||!declarationValid} onclick={declare}>Save observation</button>
 </details>{/if}
 {#if notice}<p role="status">{notice}</p>{/if}
</section>
{/snippet}
{#if header}
 <div class="header-suggestions" aria-label="Household decision support">
  <button class="header-summary" type="button" popovertarget={`${detailsId}-header`} aria-label={summaryText} title={summaryText}>
   <span class="summary-action">{summaryText}</span>
  </button>
  <div class="header-popover" popover="auto" id={`${detailsId}-header`}>{@render adviceBody()}<button type="button" popovertarget={`${detailsId}-header`} popovertargetaction="hide">Close suggestions</button></div>
 </div>
{:else if compact}
 <div class="compact-summary"><span title={view?.compactTitle??''}>Manual advice · {view?.compactText??'Awaiting a verified household issue'}</span><button type="button" popovertarget={`${detailsId}-all`}>Details</button></div>
 <div class="compact-popover" popover="auto" id={`${detailsId}-all`}>{@render adviceBody()}<button type="button" popovertarget={`${detailsId}-all`} popovertargetaction="hide">Close advice</button></div>
{:else}{@render adviceBody()}{/if}
<style>

 .header-suggestions{min-width:0;width:100%;height:100%;display:flex;align-items:center}.header-summary{display:flex;align-items:center;gap:.45rem;width:100%;height:100%;min-width:0;border:0;background:transparent;text-align:left;white-space:nowrap;padding:0 .25rem;font-size:.76rem}.summary-action{min-width:0;overflow:hidden;text-overflow:ellipsis;color:#deebf8}.header-popover{width:min(48rem,calc(100vw - 2rem));max-height:calc(100dvh - 4rem);overflow:auto;position:fixed;inset:48px 1rem auto auto;margin:0;padding:.65rem;background:#111d2c;color:#d7e3ef;border:1px solid #45617b;border-radius:.5rem;box-shadow:0 .7rem 2rem #0008}.header-popover::backdrop{background:transparent}.provisional-comparisons article{padding:.45rem 0;border-top:1px solid #34506b}

 .compact-summary{display:flex;align-items:center;gap:.4rem;min-width:0;color:#b9cce1;font-size:.65rem}.compact-summary span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.compact-summary button{min-height:22px;font-size:.65rem;padding:.1rem .3rem}.compact-popover{max-width:min(48rem,calc(100vw - 2rem));max-height:calc(100dvh - 3rem);overflow:auto;background:#111d2c;color:#d7e3ef;border:1px solid #45617b;border-radius:.5rem;padding:.7rem}.compact-popover::backdrop{background:#0008}

 .advice-details{max-width:min(44rem,calc(100vw - 2rem));max-height:calc(100dvh - 3rem);overflow:auto;background:#111d2c;color:#d7e3ef;border:1px solid #45617b;border-radius:.5rem;padding:1rem;font-size:.9rem}.advice-details::backdrop{background:#0008}.detail-button{font-size:.7rem;margin-top:.2rem}
 .decisions{min-width:0;max-height:100%;overflow:auto;color:#d7e3ef;font-size:.77rem;background:#111d2c;border:1px solid #34506b;border-radius:.45rem;padding:.4rem .55rem}.heading{display:flex;gap:.7rem;justify-content:space-between;align-items:baseline}.heading span,.basis,.when,.status{color:#a9bacd}.heading span{font-size:.68rem;white-space:nowrap}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:.6rem}.action{display:block;margin-top:.35rem}p{margin:.25rem 0;line-height:1.3}summary{cursor:pointer;color:#b7d2ef;padding:.25rem 0}.feedback{display:flex;flex-wrap:wrap;gap:.3rem;margin-top:.4rem}button,select,input{font:inherit;background:#182d43;color:#e1eefa;border:1px solid #45617b;border-radius:.3rem;padding:.25rem .4rem;min-height:30px}button{cursor:pointer}button:focus-visible,summary:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid #65b5ff;outline-offset:2px}button:disabled{opacity:.6}.readiness{margin-top:.3rem}.tiny{font-size:.68rem;padding:.18rem .4rem}.tiny .cards{display:block}.tiny .feedback{gap:.2rem}label{display:inline-flex;align-items:center;gap:.3rem;margin:.3rem}
</style>
