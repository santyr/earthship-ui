<script>
  import { onDestroy } from 'svelte';
  import ControlButton from './ControlButton.svelte';
  import { controlRowStore, presentationScope } from '../presentation/state.js';
  import { controlPresentation, submitInteraction } from '../controls/interactionState.js';
  let { controlId, label = controlId, onColor = '#22c55e' } = $props();
  const controls = presentationScope('controls');
  const selected = $derived(controlRowStore(controls, controlId));
  const fallback = { view: { enabled: false, value: null, valueLabel: 'Unavailable', reason: 'Control presentation unavailable' },
    isOn: false, activationMode: 'hold', statusText: 'Unavailable', title: 'Control presentation unavailable',
    commandContract: '', hint: '', phases: { unavailable: { label: 'Unavailable', tone: 'muted' } } };
  const prepared = $derived($selected?.row
    ?? { ...fallback, label, descriptionId: `control-${controlId}-description` });
  const outcome = $derived($controlPresentation.snapshot?.data?.controls?.[controlId] ?? null);
  let request;
  async function submit() {
    request?.abort();
    request = new AbortController();
    return submitInteraction(controlId, prepared.commandContract, { signal: request.signal });
  }
  onDestroy(() => request?.abort());
</script>
<ControlButton {prepared} phaseLabels={$selected?.phases} {outcome} managedOutcome={true} outcomeAvailable={$controlPresentation.connection === 'connected'} onSubmit={submit} {onColor} />
