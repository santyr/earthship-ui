<script>
  import { onDestroy } from 'svelte';
  import ControlButton from '../ui/ControlButton.svelte';
  import { presentationScope } from '../presentation/state.js';
  import { createShadePolicyTransport } from './policyTransport.js';
  const prepared = presentationScope('shade-policy');
  const legacy = $derived($prepared.connection === 'unsupported');
  const policy = createShadePolicyTransport({ pollPresentation: () => legacy });
  $effect(() => { if (legacy) void policy.refresh(); });
  onDestroy(() => policy.close());
  // Fixed unavailable placeholders identify the controls during transport loss.
  const unavailable = [['kitchen', 'Kitchen'], ['living', 'Living Room'], ['bathroom', 'Bathroom'], ['bedroom', 'Bedroom']].map(([id, label]) => ({
    id, label, isOn: false, activationMode: 'hold', commandContract: null,
    statusText: 'Unavailable', title: 'Policy presentation unavailable', hint: '',
    view: { enabled: false, value: null, valueLabel: 'Unavailable', reason: 'Policy presentation unavailable' },
    phases: { unavailable: { label: 'Unavailable', tone: 'muted' } },
  }));
  const display = $derived((legacy ? $policy.snapshot : $prepared.snapshot)?.data);
  const rows = $derived(display?.controls ?? unavailable);
  let error = $state('');
  let errorZone = $state('');
  async function submit(row) {
    error = ''; errorZone = row.id;
    const result = await policy.submit(row.id, row.commandContract);
    if (result.phase === 'unknown') error = result.reason;
    return result;
  }
</script>
{#each rows as row (row.id)}
  <div class="policy-control" data-shade-automation-zone={row.id}>
    <ControlButton prepared={row} phaseLabels={display?.phases} interactionBlocked={$policy.busy} onSubmit={() => submit(row)} />
    {#if $policy.busy && errorZone === row.id}<span role="status">Saving…</span>{/if}
    {#if error && errorZone === row.id}<span class="policy-error" role="alert">{error}</span>{/if}
  </div>
{/each}
<style>
  .policy-control { display: grid; grid-template-rows: minmax(0, 1fr) auto; min-width: 0; min-height: 0; }
  .policy-error { color: #efb4a3; font-size: .65rem; line-height: 1.2; }
</style>
