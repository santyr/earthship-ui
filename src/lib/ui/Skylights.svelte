<script>
  import { onDestroy } from 'svelte';
  import { presentationScope } from '../presentation/state.js';
  import { createSkylightTransport } from '../skylights/transport.js';
  const presentation = presentationScope('skylights');
  const legacy = $derived($presentation.connection === 'unsupported');
  let legacyView = $state(null), legacyStatus = $state('Loading Skylights…');
  const view = $derived(legacy ? legacyView : $presentation.snapshot?.data ?? null);
  const connecting = $derived($presentation.connection === 'connecting' || $presentation.snapshot?.reason === 'not-ready');
  const status = $derived(legacy ? legacyStatus : connecting ? 'Loading Skylights…' : 'Skylights unavailable');
  let submitting = $state(false), notice = $state('');
  let commandController, commandDeadline, legacyTransport;
  $effect(() => {
    if (!legacy) return;
    legacyTransport = createSkylightTransport({ onView: value => { legacyView = value; },
      onStatus: value => { legacyStatus = value; } });
    return () => { legacyTransport.close(); legacyTransport = null; };
  });
  onDestroy(() => { clearTimeout(commandDeadline); commandController?.abort(); });
  async function command(action, value) {
    if (submitting) return;
    submitting = true; notice = ''; commandController = new AbortController();
    commandDeadline = setTimeout(() => commandController?.abort(), 5000);
    try {
      const response = await fetch('/api/skylights/v1/commands', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, value }), signal: commandController.signal });
      if (!response.ok) throw Error('Request unavailable');
      notice = 'Request sent';
      await legacyTransport?.refresh();
    } catch { notice = 'Request unavailable; check current observations'; }
    finally { clearTimeout(commandDeadline); commandDeadline = null; commandController = null; submitting = false; }
  }
</script>
<section class="skylights" aria-label="Lights">
  <h3>Lights</h3>
  {#if view}
    <p class="status" aria-live="polite">{view.statusLabel}</p>
    <label class="switch"><span>{view.power.label}</span><input aria-label="All Skylights" type="checkbox" checked={view.power.checked}
      disabled={!view.power.enabled || submitting} onchange={e => command('power', e.currentTarget.checked)} /></label>
    <label class="slider"><span>{view.brightness.label}</span><input aria-label="Skylight brightness, percent" type="range"
      min={view.brightness.min} max={view.brightness.max} step={view.brightness.step} value={view.brightness.value}
      disabled={!view.brightness.enabled || submitting} onchange={e => command('brightness', e.currentTarget.value)} /></label>
    <label class="switch"><span>Circadian white</span><input aria-label="Skylight circadian white" type="checkbox" checked={view.circadian.checked}
      disabled={!view.circadian.enabled || submitting} onchange={e => command('circadian', e.currentTarget.checked)} /></label>
    <p class="temperature">{view.temperature.label}</p>
    <p class="detail" aria-live="polite">{view.circadian.label}</p>
    <label class="slider"><span>Manual white temperature</span><input aria-label="Manual Skylight white temperature, Kelvin" type="range"
      min={view.temperature.min} max={view.temperature.max} step={view.temperature.step} value={view.temperature.value}
      disabled={!view.temperature.enabled || submitting} onchange={e => command('temperature', e.currentTarget.value)} /></label>
    <p class="detail">Turn off circadian for manual temperature.</p>
    <p class="installation">{view.installationLabel}</p>
  {:else}<p class="status" role="status">{status}</p>{/if}
  {#if notice}<p class="detail" role="status">{notice}</p>{/if}
</section>
<style>
 .skylights{display:flex;flex-direction:column;gap:.7rem;min-width:0;height:100%;overflow:auto;padding:.2rem;color:#e6edf3}
 h3{font-size:1rem;margin:0}.status,.temperature{font-size:.9rem;margin:0;color:#facc15}
 .switch{display:flex;align-items:center;justify-content:space-between;gap:.5rem;padding:.45rem 0}
 .switch input{width:1.4rem;height:1.4rem;accent-color:#eab308}.slider{display:flex;flex-direction:column;gap:.45rem;font-size:.82rem}
 .slider input{width:100%;accent-color:#eab308}.detail,.installation{font-size:.74rem;line-height:1.4;color:#aeb8c5;margin:0}
 .installation{margin-top:auto;padding-top:.4rem}input:disabled{opacity:.45}
</style>
