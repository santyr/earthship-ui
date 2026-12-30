<script>
  import SolarOutlook from '../lib/ui/SolarOutlook.svelte';
  import { SHARED_STATE_ENABLED } from '../lib/household/stateModeFlag.js';
  import ShadeManualControls from '../lib/shades/ShadeManualControls.svelte';
  import ShadeObservations from '../lib/ui/ShadeObservations.svelte';
  import { onDestroy } from 'svelte';
  import { presentationScope } from '../lib/presentation/state.js';
  import { createShadePreviewTransport } from '../lib/shades/previewTransport.js';
  const screen = presentationScope('shades');
  const previewTransport = createShadePreviewTransport();
  const data = $derived($screen.snapshot?.data);
  const slots = $derived(data?.slots ?? []);
  const views = $derived(data?.views ?? []);
  const previewMode = $derived(data?.previewMode === true);
  let viewIndex = $state(0);
  const view = $derived(views[viewIndex] ?? views[0]);
  const rooms = $derived((view?.rooms ?? []).map(id => data.groups.find(room => room.id === id)).filter(Boolean));
  const allDisplay = $derived(data?.all ?? { label: 'Unavailable', positionLabel: '—', caption: 'unavailable', openPercent: null, closedPercent: 0, ariaValueText: 'Unavailable' });
  const allOpen = $derived(allDisplay.openPercent);
  const adjustmentTargets = $derived(data?.previewTargets ?? []);
  let adjustmentDialog;
  let adjustmentTarget = $state('all');
  let adjustmentPercent = $state();
  let adjustmentInput = $state();
  let adjustmentValid = $state(false);
  let adjustmentMixed = $state(false);
  $effect(() => { adjustmentPercent; data?.percentageInput; adjustmentValid = Boolean(previewMode && data?.percentageInput && adjustmentInput?.validity.valid); });
  let activeTouch = null, recentTouchCommit = null, pressedTimer, finalTouchFrame;
  let pressedAction = $state('');
  let previewError = $state('');
  let mounted = true, interactionEpoch = 0;
  const touchEventGuardMs = 150;
  function selectAdjustmentTarget(id) {
    const target = adjustmentTargets.find(candidate => candidate.id === id);
    if (!previewMode || !target) return;
    adjustmentTarget = id; adjustmentMixed = target.openPercent === null;
    adjustmentPercent = target.openPercent ?? undefined;
  }
  function openAdjustment() { if (previewMode) { selectAdjustmentTarget('all'); adjustmentDialog.showModal(); } }
  function applyAdjustment() {
    if (!previewMode || !adjustmentValid) return;
    previewButton(adjustmentTarget, adjustmentPercent, 'precision-apply'); adjustmentDialog.close();
  }
  function adjustInput(action) {
    if (!previewMode || !adjustmentInput) return;
    if (action.kind === 'step') adjustmentInput.stepUp(action.steps);
    else if (action.kind === 'value') adjustmentInput.value = action.value;
    adjustmentPercent = adjustmentInput.valueAsNumber;
  }
  function releaseInput() {
    interactionEpoch++;
    if (activeTouch?.frame) cancelAnimationFrame(activeTouch.frame);
    if (finalTouchFrame) cancelAnimationFrame(finalTouchFrame);
    if (activeTouch?.element.hasPointerCapture?.(activeTouch.pointerId)) activeTouch.element.releasePointerCapture(activeTouch.pointerId);
    activeTouch = null; finalTouchFrame = null; recentTouchCommit = null;
    clearTimeout(pressedTimer); previewTransport.reset(); adjustmentDialog?.close();
  }
  $effect(() => { if (!previewMode) releaseInput(); });
  onDestroy(() => { mounted = false; releaseInput(); previewTransport.close(); });
  async function publishPreview(targetId, percent) {
    if (!previewMode || !Number.isInteger(percent)) return;
    previewError = '';
    const generation = ++interactionEpoch;
    const accepted = await previewTransport.submit(targetId, percent);
    if (mounted && generation === interactionEpoch && !accepted) previewError = 'Preview update unavailable; no automatic retry.';
  }
  function previewButton(targetId, percent, key) {
    void publishPreview(targetId, percent); pressedAction = key;
    clearTimeout(pressedTimer); pressedTimer = setTimeout(() => pressedAction = '', 450);
  }
  function commitPreview(targetId, event) {
    if (activeTouch?.element === event.currentTarget
        || (recentTouchCommit?.element === event.currentTarget && Date.now() - recentTouchCommit.at < touchEventGuardMs)) return;
    publishPreview(targetId, Number(event.currentTarget.value));
  }

  function updateTouchPreview(targetId, event) {
    const element = event.currentTarget;
    const bounds = element.getBoundingClientRect();
    if (bounds.height <= 0) return;
    const percent = Math.max(0, Math.min(100, Math.round(100 * (bounds.bottom - event.clientY) / bounds.height)));
    element.value = String(percent);
    // Pointer geometry is rendering/input handling only.
    if (activeTouch) {
      activeTouch.percent = percent;
      if (activeTouch.frame) cancelAnimationFrame(activeTouch.frame);
      const touch = activeTouch;
      touch.frame = requestAnimationFrame(() => {
        if (activeTouch === touch) element.value = String(touch.percent);
      });
    }
  }

  function startTouchPreview(targetId, event) {
    if (!previewMode || !['touch', 'pen'].includes(event.pointerType) || activeTouch) return;
    activeTouch = { element: event.currentTarget, pointerId: event.pointerId, percent: null, frame: null };
    event.currentTarget.setPointerCapture(event.pointerId);
    event.preventDefault();
    updateTouchPreview(targetId, event);
  }

  function moveTouchPreview(targetId, event) {
    if (activeTouch?.element !== event.currentTarget || activeTouch.pointerId !== event.pointerId) return;
    event.preventDefault();
    updateTouchPreview(targetId, event);
  }

  function endTouchPreview(targetId, event) {
    if (activeTouch?.element !== event.currentTarget || activeTouch.pointerId !== event.pointerId) return;
    event.preventDefault();
    if (event.type === 'pointerup') updateTouchPreview(targetId, event);
    const percent = activeTouch.percent;
    const element = event.currentTarget;
    if (activeTouch.frame) cancelAnimationFrame(activeTouch.frame);
    activeTouch = null;
    recentTouchCommit = { element, at: Date.now() };
    if (event.type === 'pointerup' && percent !== null) {
      element.value = String(percent);
      finalTouchFrame = requestAnimationFrame(() => {
        finalTouchFrame = null;
        if (activeTouch?.element !== element) element.value = String(percent);
      });
      publishPreview(targetId, percent);
    }
  }

</script>

<div class="shades-page" data-shades-page>
  <header class="page-heading">
    <div>
      <h1>Window shades</h1>
      <p>{data?.countsLabel ?? 'Shade presentation unavailable'}</p>
    </div>
    <div class="shade-guidance"><ShadeObservations /></div>
    {#if SHARED_STATE_ENABLED}<SolarOutlook field="shadeLabel" />{/if}
    <div class="release-state">
      <div role="status">{data?.releaseLabel ?? 'Presentation unavailable · movement disabled'}</div>
      {#if previewError}<div role="alert">{previewError}</div>{/if}
      <ShadeManualControls />
    </div>
  </header>

  <div class="page-selector" aria-label="Shade views">
    <div class="selector-actions">
      {#each views as option, index (option.id)}
        <button type="button" class:active={viewIndex === index} aria-pressed={viewIndex === index} onclick={() => viewIndex = index}>{option.label}</button>
      {/each}
    </div>
    <div class="all-actions" aria-label="All shade controls">
      <span>All 26 shades</span>
      <button type="button" disabled={!previewMode} aria-label="Set shade percentage" onclick={openAdjustment}>Set %</button>
      <button type="button" class:pressed={pressedAction === 'all-open'} disabled={!previewMode} title={previewMode ? 'Preview only; no shade command' : 'Movement remains disabled until commissioning'} onclick={() => previewButton('all', 100, 'all-open')}>Open all</button>
      <button type="button" class:pressed={pressedAction === 'all-close'} disabled={!previewMode} title={previewMode ? 'Preview only; no shade command' : 'Movement remains disabled until commissioning'} onclick={() => previewButton('all', 0, 'all-close')}>Close all</button>
    </div>
  </div>

  <div class="shades-layout">
    <article class="shade-card master-card group-card" aria-label={`All 26 shades: ${allDisplay.label}`}>
      <div class="card-top"><span class="shade-number">ALL</span></div>
      <div class="card-name">26 shades</div>
      <div class="position-row">
        <span class="position-value">{allDisplay.positionLabel}</span>
        <span class="position-caption">{allDisplay.caption}</span>
      </div>
      <div class="window-control" class:unknown={!previewMode && allOpen === null} class:mixed={previewMode && allOpen === null} style:--closed-percent={`${allDisplay.closedPercent}%`}>
        <div class="window-glass" aria-hidden="true"><div class="shade-fabric"></div></div>
        <input type="range" min="0" max="100" step="1" value={allOpen ?? 50} disabled={!previewMode}
          onchange={(event) => commitPreview('all', event)}
          onpointerdown={(event) => startTouchPreview('all', event)}
          onpointermove={(event) => moveTouchPreview('all', event)}
          onpointerup={(event) => endTouchPreview('all', event)}
          onpointercancel={(event) => endTouchPreview('all', event)}
          aria-label={`All 26 shades ${previewMode ? 'local preview percent open' : 'percent open; movement disabled until commissioning'}`}
          aria-valuetext={allDisplay.ariaValueText} />
      </div>
    </article>
    <div class="zones" aria-label="{view?.label ?? 'Unavailable'} shade zones">
      {#each rooms as room (room.id)}
      {@const cards = room.members.map(number => slots.find(slot => slot.number === number)).filter(Boolean)}
      {@const groupDisplay = room.display}
      {@const groupOpen = groupDisplay.openPercent}
      <section class="zone" aria-label="{room.label} shades">
        <div class="zone-heading">
          <div class="zone-title"><h2>{room.label}</h2><span>{room.countLabel}</span><span class="sensor-evidence">{room.temperatureLabel}</span></div>
          <div class="zone-actions" aria-label="{room.label} controls">
            <button type="button" class:pressed={pressedAction === `${room.id}-open`} disabled={!previewMode} title={previewMode ? 'Preview only; no shade command' : 'Movement remains disabled until commissioning'} onclick={() => previewButton(room.id, 100, `${room.id}-open`)}>Open {room.label}</button>
            <button type="button" class:pressed={pressedAction === `${room.id}-close`} disabled={!previewMode} title={previewMode ? 'Preview only; no shade command' : 'Movement remains disabled until commissioning'} onclick={() => previewButton(room.id, 0, `${room.id}-close`)}>Close {room.label}</button>
          </div>
        </div>
        <div class="shade-grid" style:--columns={room.columns}>
          <article class="shade-card group-card" aria-label="{room.label} group: {groupDisplay.label}">
            <div class="card-top">
              <span class="shade-number">ZONE</span>
            </div>
            <div class="card-name">{room.groupLabel}</div>
            <div class="position-row">
              <span class="position-value">{groupDisplay.positionLabel}</span>
              <span class="position-caption">{groupDisplay.caption}</span>
            </div>
            <div class="window-control" class:unknown={!previewMode && groupOpen === null} class:mixed={previewMode && groupOpen === null} style:--closed-percent={`${groupDisplay.closedPercent}%`}>
              <div class="window-glass" aria-hidden="true"><div class="shade-fabric"></div></div>
              <input type="range" min="0" max="100" step="1" value={groupOpen ?? 50} disabled={!previewMode}
                onchange={(event) => commitPreview(room.id, event)}
                onpointerdown={(event) => startTouchPreview(room.id, event)}
                onpointermove={(event) => moveTouchPreview(room.id, event)}
                onpointerup={(event) => endTouchPreview(room.id, event)}
                onpointercancel={(event) => endTouchPreview(room.id, event)}
                aria-label="{room.label} group {previewMode ? 'local preview percent open' : 'percent open; movement disabled until commissioning'}"
                aria-valuetext={groupDisplay.ariaValueText} />
            </div>
          </article>
          {#each cards as slot (slot.number)}
            {@const display = slot}
            {@const openPercent = slot.openPercent}
            <article class="shade-card" class:reported={!previewMode && display.state === 'reported'} style:--shade-tint={slot.tint} aria-label={slot.ariaLabel} title={slot.title}>
              <div class="card-top">
                <span class="shade-number">{slot.numberLabel}</span>
                <span class="shade-status" class:online={!previewMode && display.state === 'reported'}>{slot.statusLabel}</span>
              </div>
              <div class="position-row">
                <span class="position-value">{slot.positionLabel}</span>
                <span class="position-caption">{slot.caption}</span>
                {#if slot.requestedLabel}<span class="position-caption">{slot.requestedLabel}</span>{/if}
              </div>
              <div class="window-control" class:unknown={openPercent === null} style:--closed-percent={`${slot.closedPercent}%`}>
                <div class="window-glass" aria-hidden="true"><div class="shade-fabric"></div></div>
                <input type="range" min="0" max="100" step="1" value={openPercent ?? 0} disabled={!previewMode}
                  onchange={(event) => commitPreview(`shade-${slot.number}`, event)}
                  onpointerdown={(event) => startTouchPreview(`shade-${slot.number}`, event)}
                  onpointermove={(event) => moveTouchPreview(`shade-${slot.number}`, event)}
                  onpointerup={(event) => endTouchPreview(`shade-${slot.number}`, event)}
                  onpointercancel={(event) => endTouchPreview(`shade-${slot.number}`, event)}
                  aria-label="{slot.label} {previewMode ? 'local preview percent open' : 'percent open; movement disabled until commissioning'}"
                  aria-valuetext={slot.ariaValueText} />
              </div>
            </article>
          {/each}
        </div>
      </section>
      {/each}
    </div>
  </div>
</div>

<dialog bind:this={adjustmentDialog} class="adjustment-dialog" aria-labelledby="shade-adjustment-title" aria-describedby="shade-adjustment-description">
  <h2 id="shade-adjustment-title">Set shade percentage</h2>
  <p id="shade-adjustment-description">Preview only — no shade commands. 100% open, 0% closed.</p>
  <label for="shade-adjustment-target">Shades to adjust</label>
  <select id="shade-adjustment-target" value={adjustmentTarget} onchange={(event) => selectAdjustmentTarget(event.currentTarget.value)}>
    {#each adjustmentTargets as target (target.id)}<option value={target.id}>{target.label}</option>{/each}
  </select>
  {#if adjustmentMixed}<p class="mixed-note">Mixed positions — choose a percentage.</p>{/if}
  <label for="shade-adjustment-percent">Percent open</label>
  <input id="shade-adjustment-percent" type="number" min={data?.percentageInput?.min} max={data?.percentageInput?.max} step={data?.percentageInput?.step} required={data?.percentageInput?.required??false} bind:value={adjustmentPercent} bind:this={adjustmentInput} inputmode="numeric" />
  <div class="adjustment-actions">
    {#each data?.percentageAdjustments??[] as action (action.id)}
      <button type="button" disabled={!previewMode || (action.requiresValue && !adjustmentValid)} onclick={() => adjustInput(action)}>{action.label}</button>
    {/each}
  </div>
  <div class="adjustment-footer">
    <button type="button" onclick={() => adjustmentDialog.close()}>Cancel</button>
    <button type="button" disabled={!previewMode || !adjustmentValid} onclick={applyAdjustment}>Apply preview</button>
  </div>
</dialog>

<style>
  .adjustment-dialog { width: min(360px, calc(100vw - 48px)); max-height: calc(100dvh - 48px); overflow-y: auto; box-sizing: border-box; border: 1px solid #7798aa; border-radius: .5rem; background: #182632; color: #edf3f8; padding: 1rem; }
  .adjustment-dialog::backdrop { background: rgb(0 0 0 / 65%); }
  .adjustment-dialog h2 { margin: 0 0 .5rem; }
  .adjustment-dialog p { font-size: .8rem; color: #bbc9d3; }
  .adjustment-dialog label { display: block; margin: .65rem 0 .3rem; font-size: .85rem; }
  .adjustment-dialog select, .adjustment-dialog input { width: 100%; min-height: 44px; box-sizing: border-box; border: 1px solid #7798aa; border-radius: .3rem; background: #101b24; color: #edf3f8; padding: .4rem; font: inherit; }
  .adjustment-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .4rem; margin-top: .6rem; }
  .adjustment-footer { display: flex; justify-content: flex-end; gap: .4rem; margin-top: 1rem; }
  .adjustment-dialog button { min-height: 44px; border: 1px solid #98bbcc; border-radius: .3rem; background: #4c7184; color: #fff; padding: .4rem .5rem; font: inherit; font-size: .82rem; cursor: pointer; }
  .adjustment-dialog button:disabled { opacity: .5; cursor: not-allowed; }
  .adjustment-dialog button:not(:disabled):active { background: #6b9baa; border-color: #d1f2f7; }
  .adjustment-dialog :focus-visible { outline: 2px solid #b6e9f0; outline-offset: 2px; }
  .shades-page { display: grid; grid-template-rows: auto auto minmax(0, 1fr); gap: .4rem; width: 100%; height: 100%; min-width: 0; min-height: 0; overflow: hidden; }
  .shade-guidance { flex:1; min-width:0; max-width:30rem; }
  .page-heading { display: flex; align-items: center; justify-content: space-between; gap: 1rem; min-height: 54px; }
  h1 { margin: 0; font-size: 1.26rem; font-weight: 650; letter-spacing: .01em; }
  .page-heading p { margin: .18rem 0 0; color: #9aa7b8; font-size: .76rem; }
  .release-state { color: #d5b677; border: 1px solid #564529; background: #211b12; border-radius: .38rem; padding: .4rem .62rem; font-size: .7rem; letter-spacing: .02em; text-align: right; }
  .page-selector { display: flex; align-items: center; justify-content: space-between; gap: .6rem; min-height: 38px; }
  .selector-actions { display: flex; gap: .35rem; }
  .selector-actions button { min-height: 36px; padding: 0 .65rem; border: 1px solid #7798aa; border-radius: .35rem; color: #f0f7fa; background: #345368; font: inherit; font-size: .79rem; cursor: pointer; white-space: nowrap; }
  .selector-actions button.active { color: #fff; border-color: #b2d5e1; background: #4c7184; }
  .selector-actions button:focus-visible { outline: 2px solid #9fc8e5; outline-offset: 2px; }
  .all-actions, .zone-actions { display: flex; align-items: center; gap: .38rem; }
  .all-actions span { color: #9aa7b8; font-size: .72rem; margin-right: .2rem; white-space: nowrap; }
  .all-actions button, .zone-actions button { min-height: 34px; border: 1px solid #a4c2ce; border-radius: .35rem; background: #4c7184; color: #fff; font: inherit; font-size: .72rem; font-weight: 600; padding: 0 .55rem; white-space: nowrap; }
  .all-actions button:not(:disabled):hover, .zone-actions button:not(:disabled):hover { background: #5c8799; }
  .all-actions button:disabled, .zone-actions button:disabled { background: #263540; border-color: #596f7d; color: #a3b6c1; cursor: not-allowed; }
  .shades-layout { display: grid; grid-template-columns: 70px minmax(0, 1fr); gap: .5rem; min-width: 0; min-height: 0; overflow: hidden; }
  .zones { display: grid; grid-template-rows: repeat(2, minmax(0, 1fr)); gap: .55rem; min-width: 0; min-height: 0; overflow: hidden; }
  .zone { display: grid; grid-template-rows: auto minmax(0, 1fr); gap: .25rem; min-width: 0; min-height: 0; overflow: hidden; }
  .zone-heading { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: .2rem .6rem; min-width: 0; }
  .zone-title { grid-column: 1; grid-row: 1; flex-wrap: wrap; }
  .zone-actions { grid-column: 2; grid-row: 1; }
  .zone-title { display: flex; align-items: baseline; gap: .48rem; }
  h2 { margin: 0; font-size: .96rem; font-weight: 650; }
  .zone-title span { color: #91a1b2; font-size: .7rem; }
  .zone-title .sensor-evidence { color: #75889b; }
  .shade-grid { display: grid; grid-template-columns: repeat(var(--columns), minmax(0, 56px)); grid-template-rows: minmax(0, 1fr); justify-content: space-evenly; align-items: center; gap: .3rem; min-width: 0; min-height: 0; overflow: hidden; }
  .shade-card { display: flex; flex-direction: column; height: 100%; min-width: 0; min-height: 0; border: 1px solid #283342; border-radius: .48rem; background: #111821; padding: .5rem .2rem; box-sizing: border-box; overflow: hidden; }
  .shade-card:not(.group-card) { border-color: color-mix(in srgb, var(--shade-tint) 44%, #283342); background: linear-gradient(180deg, color-mix(in srgb, var(--shade-tint) 12%, #111821), #111821); }
  .shade-card.reported { border-color: #5296a8; }
  .shade-card:focus-within { border-color: #8cc8d8; box-shadow: inset 0 0 0 1px #4b8290; }
  .shade-card:has(input:active) { border-color: #a9e3ed; background: #1b2e38; }
  .shade-card:has(input:active) .position-value { color: #b6f0f7; }
  .group-card { border-color: #58748a; background: #1c2d39; }
  .master-card { background: #223643; }
  .card-top, .position-row { display: flex; align-items: baseline; justify-content: space-between; gap: .2rem; min-width: 0; }
  .shade-number { color: #6f8397; font-size: .7rem; font-weight: 650; letter-spacing: .08em; }
  .shade-status { width: 6px; height: 6px; flex: none; border-radius: 50%; background: #8f9cac; font-size: 0; }
  .shade-status.online { background: #79c1cd; }
  .card-name { min-width: 0; font-size: .64rem; font-weight: 600; line-height: 1.15; white-space: nowrap; }
  .position-row { flex-direction: column; align-items: flex-start; gap: .1rem; }
  .position-value { color: #edf3f8; font-size: 1rem; line-height: 1; font-weight: 600; white-space: nowrap; }
  .position-caption { color: #9aa7b8; font-size: .62rem; }
  .window-control { position: relative; display: flex; flex: 1 1 auto; align-items: center; justify-content: flex-start; min-height: 72px; padding-top: .35rem; }
  .window-glass { position: relative; width: 18px; height: 100%; margin-left: 3px; flex: none; border: 2px solid #7890a4; background: linear-gradient(180deg, #233e4a, #1b313d); box-sizing: border-box; overflow: hidden; }
  .window-glass::after { content: ''; position: absolute; inset: 0; border: 2px solid #23313c; pointer-events: none; }
  .shade-fabric { width: 100%; height: var(--closed-percent); background: repeating-linear-gradient(180deg, #8b9aa3 0, #8b9aa3 7px, #778791 8px); }
  .window-control.unknown .window-glass { border-color: #3c4b59; background: #1b2732; }
  .window-control.unknown .shade-fabric { display: none; }
  .window-control.mixed .window-glass { background: repeating-linear-gradient(135deg, #20313f 0, #20313f 8px, #304355 8px, #304355 16px); }
  .window-control.mixed .shade-fabric { display: none; }
  .window-control input[type='range'] { position: absolute; top: .35rem; left: 0; width: 100%; height: calc(100% - .35rem); margin: 0; padding: 0; box-sizing: border-box; writing-mode: vertical-lr; direction: rtl; accent-color: #78b8c8; cursor: not-allowed; touch-action: none; }
  .master-card { padding: .5rem .3rem; }
  .master-card .position-value { font-size: 1.12rem; }
  .window-control input[type='range']:disabled { opacity: .68; }
  .window-control input[type='range']:not(:disabled) { cursor: ns-resize; }
  .window-control input[type='range']:active { accent-color: #b6f0f7; }
  .all-actions button:not(:disabled):active, .zone-actions button:not(:disabled):active,
  .all-actions button.pressed, .zone-actions button.pressed { border-color: #d1f2f7; background: #6b9baa; color: #fff; box-shadow: inset 0 0 0 1px #b6e9f0; }
  .window-control.unknown input[type='range'] { opacity: .27; }
  .window-control.unknown input[type='range']::-webkit-slider-thumb { opacity: 0; }
  .window-control.unknown input[type='range']::-moz-range-thumb { opacity: 0; }
  @media (min-width: 1000px) {
    .shade-grid .shade-card { padding-top: .2rem; padding-bottom: .2rem; }
  }
  @media (max-width: 999px) {
    .zone-heading { grid-template-columns: minmax(0, 1fr) auto; }
    .zone-actions { grid-column: 2; }
  }
  @media (max-width: 899px) and (min-width: 700px) {
    .shades-page { gap: .3rem; }
    .page-heading { min-height: 44px; }
    .page-selector { min-height: 34px; }
    .selector-actions button { min-height: 32px; }
    .all-actions button { min-height: 32px; }
    .zones { gap: .35rem; }
    .shade-grid { grid-template-columns: repeat(var(--columns), minmax(0, 48px)); gap: .2rem; }
    .shade-card { padding: .2rem .15rem; }
    .shade-grid .position-value { font-size: .8rem; letter-spacing: -.02em; }
    .window-control { min-height: 72px; }
    .window-glass { width: 16px; }
  }
  @media (max-width: 899px) and (min-width: 700px) and (min-height: 541px) and (max-height: 700px) {
    .shades-page { grid-template-rows: auto auto auto; overflow-y: auto; }
    .shades-layout, .zones, .zone, .shade-grid { overflow: visible; }
    .shades-layout, .zones { min-height: max-content; }
    .shades-layout { height: calc(608px + .35rem); }
    .zones { grid-template-rows: repeat(2, 304px); }
    .zone { min-height: 304px; }
  }
  @media (max-height: 540px) { .shades-page { grid-template-rows: auto auto auto; overflow-y: auto; } .shades-layout { min-height: max-content; overflow: visible; } .zones { grid-template-rows: repeat(2, auto); min-height: max-content; overflow: visible; } .zone { grid-template-rows: auto auto; min-height: max-content; overflow: visible; } .shade-grid { grid-template-rows: auto; min-height: 190px; overflow: visible; } .shade-card { min-height: 190px; } }
  @media (max-width: 699px) { .shades-page { overflow-y: auto; } .shades-layout { grid-template-columns: minmax(0, 1fr); overflow: visible; } .master-card { min-height: 155px; } .master-card .window-control { min-height: 95px; } .zones { grid-template-rows: auto; overflow: visible; } .zone { min-height: 0; grid-template-rows: auto auto; overflow: visible; } .shade-grid { grid-template-columns: repeat(5, minmax(0, 1fr)); grid-template-rows: auto; overflow: visible; } .shade-card { min-height: 190px; } .page-selector { align-items: flex-start; flex-direction: column; gap: .4rem; } .page-heading { align-items: flex-start; } }
  @media (max-width: 520px) { .page-heading { flex-direction: column; gap: .4rem; } .release-state { text-align: left; } .shade-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
