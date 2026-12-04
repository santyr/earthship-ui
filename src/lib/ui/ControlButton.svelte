<script>
  import { holdAction } from '../actions/holdAction.js';
  // This component renders prepared fields and owns only pointer/keyboard phases.
  let { prepared, phaseLabels = null, outcome = null, interactionBlocked = false, managedOutcome = false, outcomeAvailable = true, onSubmit, onColor = '#22c55e' } = $props();
  let submissionPhase = $state('confirmed');
  let submissionReason = $state('');
  let previousOutcome = $state(null);
  let submitted = $state(false);
  const view = $derived(prepared.view);
  const outcomeKey = $derived(outcome ? `${outcome.ticketId}:${outcome.transitionAt}:${outcome.phase}` : null);
  const interactionActive = $derived(submissionPhase === 'holding' || submissionPhase === 'pending');
  const useOutcome = $derived(!interactionActive && outcome && outcomeKey !== previousOutcome);
  const activePhase = $derived(!view.enabled ? 'unavailable' : useOutcome ? outcome.phase
    : interactionActive || !managedOutcome ? submissionPhase
    : submissionPhase === 'unknown' || submitted && !outcomeAvailable ? 'unknown' : 'confirmed');
  const phases = $derived(prepared.phases ?? phaseLabels);
  const phaseView = $derived(useOutcome ? outcome : phases?.[activePhase] ?? phases?.unknown);
  const reason = $derived(useOutcome ? outcome.reason : submissionReason);
  const buttonDisabled = $derived(interactionBlocked || !view.enabled || submissionPhase === 'pending');
  const isOn = $derived(prepared.isOn);
  const activationMode = $derived(prepared.activationMode);
  const commandContract = $derived(prepared.commandContract);
  const statusText = $derived(prepared.statusText);
  const descriptionId = $derived(prepared.descriptionId);
  $effect(() => { if (view.enabled && submissionPhase === 'unavailable') submissionPhase = 'confirmed'; });
  function onPhaseChange(phase) {
    if (phase === 'holding' || phase === 'pending') { submissionReason = ''; previousOutcome = outcomeKey; }
    if (phase === 'pending') submitted = true;
    submissionPhase = phase;
  }
  async function submit() {
    const result = await onSubmit();
    submissionReason = result?.reason ?? '';
    return result;
  }
</script>

<button
  type="button"
  class="control"
  class:on={isOn}
  class:holding={activePhase === 'holding'}
  class:pending={activePhase === 'pending'}
  class:error={activePhase === 'error'}
  class:unknown={activePhase === 'unknown'}
  disabled={buttonDisabled}
  aria-pressed={view.value ? isOn : undefined}
  aria-describedby={descriptionId}
  title={prepared.title}
  use:holdAction={{
    mode: activationMode,
    disabled: buttonDisabled,
    contractKey: commandContract,
    onSubmit: submit,
    onPhaseChange,
  }}
>
  <span class="control-main">
    <span class="control-label">{prepared.label}</span>
    <span
      class="pill"
      class:unavailable={view.valueLabel === 'Unavailable'}
      style="--active-color: {onColor}"
    >
      {statusText}
    </span>
  </span>

  <span class="control-meta" id={descriptionId}>
    {#if view.healthLabel}
      <span class:degraded={view.healthLabel === 'Degraded'}>
        {view.healthLabel}
      </span>
    {/if}
    {#if view.reason}
      <span>{view.reason}</span>
    {/if}
    {#if view.detail}
      <span class="detail">{view.detail}</span>
    {/if}
    {#if view.enabled && activePhase !== 'confirmed'}
      <span class="submission" data-tone={phaseView.tone}>{phaseView.label}</span>
      {#if reason && (activePhase === 'error' || activePhase === 'unknown')}
        <span class="submission-reason" data-tone={phaseView.tone}>{reason}</span>
      {/if}
    {:else if view.enabled}
      <span class="hint">
        {prepared.hint}
      </span>
    {/if}
  </span>

  {#if activePhase === 'holding'}
    <span class="hold-progress" aria-hidden="true"></span>
  {/if}
</button>

<style>
  .control {
    position: relative;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 0.28rem;
    width: 100%;
    min-width: 0;
    min-height: 0;
    height: 100%;
    box-sizing: border-box;
    overflow: hidden;
    border: 1px solid #252c3a;
    border-radius: 0.62rem;
    background: #0d1118;
    color: #e6edf3;
    padding: 0.52rem 0.68rem;
    font: inherit;
    text-align: left;
    cursor: pointer;
    touch-action: none;
    -webkit-user-select: none;
    user-select: none;
  }

  .control:not(:disabled):focus-visible {
    outline: 2px solid #60a5fa;
    outline-offset: 2px;
  }

  .control:disabled {
    cursor: not-allowed;
    background: #0b0e14;
    border-color: #1c2230;
  }

  .control-main {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.45rem;
    min-width: 0;
  }

  .control-label {
    min-width: 0;
    overflow: hidden;
    color: #d8dee9;
    font-size: clamp(0.8rem, 1vw, 0.92rem);
    font-weight: 650;
    line-height: 1.1;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .pill {
    flex: 0 0 auto;
    border: 1px solid #374151;
    border-radius: 999px;
    background: #252b36;
    color: #d9e0e8;
    padding: 0.16rem 0.52rem;
    font-size: 0.64rem;
    font-weight: 750;
    line-height: 1.2;
    letter-spacing: 0.035em;
    white-space: nowrap;
  }

  .control.on .pill {
    border-color: var(--active-color);
    background: var(--active-color);
    color: #07100a;
  }

  .control.on:disabled .pill {
    border-color: color-mix(in srgb, var(--active-color) 65%, #4b5563);
    filter: saturate(0.72);
  }

  .pill.unavailable {
    border-color: #303744;
    background: #171c25;
    color: #7f8999;
  }

  .control-meta {
    display: flex;
    align-items: center;
    gap: 0.3rem;
    min-width: 0;
    overflow: hidden;
    color: #8791a1;
    font-size: clamp(0.62rem, 0.75vw, 0.7rem);
    line-height: 1.15;
    white-space: nowrap;
  }

  .control-meta > span {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .control-meta > span + span::before {
    content: '·';
    margin-right: 0.3rem;
    color: #4b5563;
  }

  .degraded {
    flex: 0 0 auto;
    flex-shrink: 0;
  }

  .degraded,
  .submission[data-tone='warning'],
  .submission-reason[data-tone='warning'] {
    color: #f59e0b;
  }

  .submission[data-tone='error'],
  .submission-reason[data-tone='error'] {
    color: #ef4444;
  }

  .submission[data-tone='success'] {
    color: #22c55e;
  }

  .hint {
    color: #6f7a8a;
  }

  .hold-progress {
    position: absolute;
    left: 0;
    bottom: 0;
    width: 100%;
    height: 3px;
    background: #22c55e;
    transform-origin: left;
    animation: fill-hold 600ms linear forwards;
  }

  .control.error {
    border-color: #7f1d1d;
  }

  .control.unknown {
    border-color: #92400e;
  }

  @keyframes fill-hold {
    from { transform: scaleX(0); }
    to { transform: scaleX(1); }
  }

  @media (prefers-reduced-motion: reduce) {
    .hold-progress {
      animation-timing-function: steps(2, end);
    }
  }
</style>
