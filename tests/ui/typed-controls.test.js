// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest';
import fs from 'node:fs';
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import(
  '../../node_modules/svelte/src/index-client.js'
));

const mocks = vi.hoisted(() => ({ submitInteraction: vi.fn() }));

vi.mock('../../src/lib/presentation/state.js', async importOriginal => {
  const actual = await importOriginal();
  const { writable } = await import('svelte/store');
  const scopes = new Map();
  return { ...actual, presentationScope(scope) {
    if (!scopes.has(scope)) scopes.set(scope, writable({ connection: 'connected', snapshot: null }));
    return scopes.get(scope);
  } };
});

vi.mock('../../src/lib/controls/interactionState.js', async () => {
  const { writable } = await import('svelte/store');
  return { controlPresentation: writable({ connection: 'connected', snapshot: null }),
    submitInteraction: mocks.submitInteraction };
});

import { presentationScope } from '../../src/lib/presentation/state.js';
import { controlPresentation } from '../../src/lib/controls/interactionState.js';
import { CONTROL_CATALOG } from '../../src/lib/controls/catalog.js';
import { prepareControls } from '../../src/server/presentation/controls.js';
import Toggle from '../../src/lib/ui/Toggle.svelte';
import Controls from '../../src/screens/Controls.svelte';

let itemStates, providers, options, current;
function publish() {
  const nowMs = Date.now();
  const items = { ...itemStates };
  if (options.ownerTransitioning) items.NightLoadOverride_Result = JSON.stringify({ status: 'running' });
  const acquisition = Object.fromEntries([...Object.keys(items), ...Object.keys(providers).map(uid => 'thing:' + uid)]
    .map(name => [name, nowMs]));
  current = prepareControls({ items, things: providers, acquisition }, { nowMs,
    releaseMode: options.releaseMode, capabilities: options.capabilities }).data;
  presentationScope('controls').set({ connection: 'connected', snapshot: { status: 'available', data: current } });
}
function setItems(states) { itemStates = states; publish(); }
function setProviders(states) { providers = states; publish(); }
function renderToggle({ props: { control, providerStatus, ...settings } }) {
  options = settings;
  if (providerStatus && control.providerThingUid) providers = { ...providers, [control.providerThingUid]: providerStatus };
  publish();
  const controlId = Object.keys(CONTROL_CATALOG).find(id => CONTROL_CATALOG[id] === control);
  return render(Toggle, { props: { controlId, label: control.label } });
}
function renderControls({ props }) { options = props; publish(); return render(Controls); }
function commandContract(id) { return current.controls.find(row => row.id === id).commandContract; }
function setOutcome(id, phase, label, reason) {
  controlPresentation.set({ connection: 'connected', snapshot: { data: { controls: { [id]: {
    ticketId: 'fixture-ticket-1', transitionAt: new Date().toISOString(), phase, label, reason, tone: 'critical',
  } } } } });
}
function reset() {
  vi.useFakeTimers();
  mocks.submitInteraction.mockReset();
  mocks.submitInteraction.mockResolvedValue({ phase: 'accepted' });
  itemStates = {};
  providers = {};
  options = {};
  controlPresentation.set({ connection: 'connected', snapshot: null });
  publish();
}

function pointer(type, pointerId = 1) {
  const event = new Event(type, { bubbles: true, cancelable: true });
  Object.defineProperty(event, 'pointerId', { value: pointerId });
  return event;
}

describe('typed controls UI', () => {
  beforeEach(reset);

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it('never renders missing, NULL, UNDEF, or unknown state as OFF', () => {
    for (const value of [undefined, null, 'NULL', 'UNDEF', 'MAYBE']) {
      setItems({ LivingRoomCircadian_Enable: value });
      const view = renderToggle({
        props: { control: CONTROL_CATALOG.circadian },
      });

      const button = screen.getByRole('button', { name: /Circadian/i });
      expect(button).toBeDisabled();
      expect(button).toHaveTextContent('Unavailable');
      expect(button).not.toHaveTextContent(/\bOFF\b/);
      view.unmount();
    }
  });

  it('renders provider OFFLINE explicitly and enables a recovered light in safe-compat', async () => {
    const control = CONTROL_CATALOG.skylights;
    setItems({ [control.stateItem]: 'OFF' });
    setProviders({
      [control.providerThingUid]: {
        status: 'OFFLINE',
        statusDetail: 'COMMUNICATION_ERROR',
        description: 'No route to host',
      },
    });
    renderToggle({ props: { control, releaseMode: 'safe-compat' } });

    const button = screen.getByRole('button', { name: /Skylights \(all 3\)/i });
    expect(button).toBeDisabled();
    expect(button).toHaveTextContent('Provider OFFLINE');
    expect(button).toHaveTextContent('No route to host');

    setProviders({
      [control.providerThingUid]: {
        status: 'ONLINE',
        statusDetail: 'NONE',
        description: '',
      },
    });

    await vi.waitFor(() => {
      expect(button).not.toBeDisabled();
      expect(button).toHaveTextContent('OFF');
    });
    expect(mocks.submitInteraction).not.toHaveBeenCalled();
  });

  it('submits the virtual circadian policy once after a 600 ms hold', async () => {
    setItems({
      LivingRoomCircadian_Enable: 'OFF',
      LivingRoomCircadian_LastResult: 'ok',
    });
    renderToggle({ props: {
      control: CONTROL_CATALOG.circadian,
      releaseMode: 'safe-compat',
    } });

    const button = screen.getByRole('button', { name: /Circadian/i });
    button.dispatchEvent(pointer('pointerdown'));
    vi.advanceTimersByTime(599);
    expect(mocks.submitInteraction).not.toHaveBeenCalled();

    vi.advanceTimersByTime(1);
    await vi.waitFor(() => {
      expect(mocks.submitInteraction).toHaveBeenCalledWith(
        'circadian', commandContract('circadian'), expect.objectContaining({ signal: expect.any(AbortSignal) }),
      );
    });
    expect(mocks.submitInteraction).toHaveBeenCalledTimes(1);
    setOutcome('circadian', 'accepted', 'Accepted', 'accepted');
    await vi.waitFor(() => expect(button).toHaveTextContent('Accepted'));
  });

  it('submits Skylights group OFF after one click', async () => {
    const control = CONTROL_CATALOG.skylights;
    setItems({ [control.stateItem]: 'ON' });
    renderToggle({ props: {
      control,
      providerStatus: { status: 'ONLINE' },
      releaseMode: 'safe-compat',
    } });

    const button = screen.getByRole('button', { name: /Skylights \(all 3\)/i });
    expect(button).toHaveTextContent('Tap to toggle');
    await fireEvent.click(button);

    await vi.waitFor(() => {
      expect(mocks.submitInteraction).toHaveBeenCalledWith(
        'skylights', commandContract('skylights'), expect.objectContaining({ signal: expect.any(AbortSignal) }),
      );
    });
    expect(mocks.submitInteraction).toHaveBeenCalledTimes(1);
  });

  it('renders the default development release as maintenance and cannot submit', () => {
    setItems({
      LivingRoomCircadian_Enable: 'OFF',
      LivingRoomCircadian_LastResult: 'ok',
    });
    renderToggle({ props: { control: CONTROL_CATALOG.circadian } });

    const button = screen.getByRole('button', { name: /Circadian/i });
    expect(button).toBeDisabled();
    expect(button).toHaveTextContent('Maintenance release');

    button.dispatchEvent(pointer('pointerdown'));
    vi.advanceTimersByTime(1_200);
    expect(mocks.submitInteraction).not.toHaveBeenCalled();
  });

  it('cancels a hold when live state changes the pending command contract', async () => {
    setItems({
      LivingRoomCircadian_Enable: 'OFF',
      LivingRoomCircadian_LastResult: 'ok',
    });
    renderToggle({ props: {
      control: CONTROL_CATALOG.circadian,
      releaseMode: 'safe-compat',
    } });

    const button = screen.getByRole('button', { name: /Circadian/i });
    button.dispatchEvent(pointer('pointerdown'));
    vi.advanceTimersByTime(300);
    setItems({
      LivingRoomCircadian_Enable: 'ON',
      LivingRoomCircadian_LastResult: 'ok',
    });
    await vi.waitFor(() => expect(button).toHaveAttribute('aria-pressed', 'true'));
    vi.advanceTimersByTime(400);

    expect(mocks.submitInteraction).not.toHaveBeenCalled();
  });

  it('accepts a new health receipt arriving between clock ticks', async () => {
    setItems({LivingRoomCircadian_Enable:'ON',LivingRoomCircadian_LastResult:`healthy checkedAt=${new Date().toISOString()} target=4500K`});
    renderToggle({props:{control:CONTROL_CATALOG.circadian,releaseMode:'safe-compat'}});
    await vi.advanceTimersByTimeAsync(1_000);
    setItems({LivingRoomCircadian_Enable:'ON',LivingRoomCircadian_LastResult:`healthy checkedAt=${new Date().toISOString()} target=4550K`});
    await vi.advanceTimersByTimeAsync(0);
    expect(screen.getByText('Healthy')).toBeInTheDocument();
  });

  it('withdraws circadian health in the server update at expiry', async () => {
    setItems({LivingRoomCircadian_Enable:'ON',LivingRoomCircadian_LastResult:`healthy checkedAt=${new Date().toISOString()} target=4500K`});
    renderToggle({props:{control:CONTROL_CATALOG.circadian,releaseMode:'safe-compat'}});
    expect(screen.getByText('Healthy')).toBeInTheDocument();
    await vi.advanceTimersByTimeAsync(10 * 60_000 + 10_000);
    publish();
    await vi.advanceTimersByTimeAsync(0);
    expect(screen.getByText('Health unavailable')).toBeInTheDocument();
  });

  it('renders circadian execution health separately from desired policy', () => {
    setItems({
      LivingRoomCircadian_Enable: 'ON',
      LivingRoomCircadian_LastResult: 'skip-backoff for living room bulbs',
    });
    renderToggle({ props: {
      control: CONTROL_CATALOG.circadian,
      releaseMode: 'safe-compat',
    } });

    const button = screen.getByRole('button', { name: /Circadian/i });
    expect(button).toHaveTextContent('ON');
    expect(button).toHaveTextContent('Degraded');
    expect(button).toHaveTextContent('skip-backoff');
    expect(button).not.toBeDisabled();
    expect(screen.getByText('Degraded')).toHaveClass('degraded');
    const source = fs.readFileSync('src/lib/ui/ControlButton.svelte', 'utf8');
    expect(source).toMatch(/\.degraded\s*\{[^}]*flex-shrink:\s*0/s);
  });

  it('keeps Goat Cam operable at night with its feeder coupling visible', () => {
    // Override-independent (operator instruction 2026-07-26): OverrideSwitch
    // ON must not lock the cam tile the way it locks dishwasher/shureflo.
    setItems({
      Goat_Plugs_Outlet1_Switch: 'OFF',
      OverrideSwitch: 'ON',
      FeederOverride: 'ON',
    });
    renderToggle({ props: {
      control: CONTROL_CATALOG.goatCam,
      capabilities: { 'night-load-owner-v1': true },
      providerStatus: { status: 'ONLINE' },
      releaseMode: 'full',
    } });

    const button = screen.getByRole('button', { name: /Goat Cam/i });
    expect(button).not.toBeDisabled();
    expect(button).not.toHaveTextContent('Owned by Night Load Override');
    expect(button).toHaveTextContent('Feeder policy override ON');
  });

  it('retains the active class for a disabled ON Dishwasher control', () => {
    setItems({
      Dish_Washer_Power: 'ON',
      OverrideSwitch: 'ON',
    });
    renderToggle({ props: { control: CONTROL_CATALOG.dishwasher } });

    const button = screen.getByRole('button', { name: /Dishwasher/i });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('aria-pressed', 'true');
    expect(button).toHaveClass('on');
    const source = fs.readFileSync('src/lib/ui/ControlButton.svelte', 'utf8');
    expect(source).toMatch(/\.control\.on\s+\.pill/);
    expect(source).toMatch(/\.control\.on:disabled\s+\.pill/);
    expect(source).not.toMatch(/\.control\.on:not\(:disabled\)\s+\.pill/);
  });

  it('keeps verified feeder and circulation disabled with status while their provider is unknown', () => {
    // Capabilities are verified live (2026-07-19 flip), but without provider
    // Thing health the actions must still fail closed with truthful status.
    setItems({
      Goat_Plugs_Outlet2_Switch: 'OFF',
      SouthOutlet_Outlet2_Switch: 'OFF',
    });
    setProviders({});
    renderControls({ props: { releaseMode: 'safe-compat' } });

    const feed = screen.getByRole('button', { name: /Feed once/i });
    const circulation = screen.getByRole('button', { name: /Request circulation/i });

    expect(feed).toBeDisabled();
    expect(feed).toHaveTextContent('Unavailable');
    expect(feed).toHaveTextContent(/read-only/i);
    expect(circulation).toBeDisabled();
    expect(circulation).toHaveTextContent('Unavailable');
    expect(circulation).toHaveTextContent(/read-only/i);
    expect(screen.getByRole('heading', { name: 'Lights' })).toBeInTheDocument();
  });

  it('does not submit any read-only control on pointer or keyboard input', async () => {
    setItems({
      Dish_Washer_Power: 'OFF',
      OverrideSwitch: 'ON',
    });
    renderToggle({ props: { control: CONTROL_CATALOG.dishwasher } });
    const button = screen.getByRole('button', { name: /Dishwasher/i });

    await fireEvent.pointerDown(button, { pointerId: 1 });
    await fireEvent.keyDown(button, { key: 'Enter' });
    vi.advanceTimersByTime(1_200);

    expect(mocks.submitInteraction).not.toHaveBeenCalled();
  });

  it('renders the override policy enabled with a hold hint once verified', () => {
    setItems({ OverrideSwitch: 'OFF' });
    renderToggle({ props: {
      control: CONTROL_CATALOG.override,
      capabilities: { 'night-load-owner-v1': true },
      releaseMode: 'full',
    } });

    const button = screen.getByRole('button', { name: /Night Load Override/i });
    expect(button).not.toBeDisabled();
    expect(button).toHaveTextContent('Hold 600 ms');
    expect(button).toHaveTextContent('Policy OFF');
  });

  it('submits one correlated owner request on hold and surfaces a denied reason', async () => {
    setItems({ Dish_Washer_Power: 'OFF', OverrideSwitch: 'OFF' });
    renderToggle({ props: {
      control: CONTROL_CATALOG.dishwasher,
      capabilities: { 'night-load-owner-v1': true },
      providerStatus: { status: 'ONLINE' },
      releaseMode: 'full',
    } });

    const button = screen.getByRole('button', { name: /Dishwasher/i });
    expect(button).not.toBeDisabled();

    button.dispatchEvent(pointer('pointerdown'));
    await vi.advanceTimersByTimeAsync(600);

    expect(mocks.submitInteraction).toHaveBeenCalledTimes(1);
    expect(mocks.submitInteraction).toHaveBeenCalledWith('dishwasher', commandContract('dishwasher'),
      expect.objectContaining({ signal: expect.any(AbortSignal) }));
    setOutcome('dishwasher', 'error', 'Failed', 'busy');

    await vi.waitFor(() => {
      expect(button).toHaveTextContent('Failed');
      expect(button).toHaveTextContent('busy');
    });
    expect(mocks.submitInteraction).toHaveBeenCalledTimes(1);
  });

  it('submits the feeder request on hold like any other correlated control', async () => {
    setItems({ Goat_Plugs_Outlet2_Switch: 'OFF' });
    renderToggle({ props: {
      control: CONTROL_CATALOG.feedOnce,
      capabilities: { 'feeder-request-v1': true },
      providerStatus: { status: 'ONLINE' },
      releaseMode: 'full',
    } });

    const button = screen.getByRole('button', { name: /Feed once/i });
    expect(button).not.toBeDisabled();

    button.dispatchEvent(pointer('pointerdown'));
    await vi.advanceTimersByTimeAsync(600);

    expect(mocks.submitInteraction).toHaveBeenCalledTimes(1);
    expect(mocks.submitInteraction).toHaveBeenCalledWith('feedOnce', commandContract('feedOnce'),
      expect.objectContaining({ signal: expect.any(AbortSignal) }));
    setOutcome('feedOnce', 'accepted', 'Accepted', 'accepted');
    await vi.waitFor(() => expect(button).toHaveTextContent('Accepted'));
    setOutcome('feedOnce', 'confirmed', 'Confirmed', 'complete');
    await vi.waitFor(() => expect(button).toHaveTextContent('Hold 600 ms'));
    expect(button).not.toHaveTextContent('Accepted');
  });

  it('disables a verified owned load while the owner is transitioning', () => {
    setItems({ Dish_Washer_Power: 'OFF', OverrideSwitch: 'OFF' });
    renderToggle({ props: {
      control: CONTROL_CATALOG.dishwasher,
      capabilities: { 'night-load-owner-v1': true },
      providerStatus: { status: 'ONLINE' },
      releaseMode: 'full',
      ownerTransitioning: true,
    } });

    const button = screen.getByRole('button', { name: /Dishwasher/i });
    expect(button).toBeDisabled();
    expect(button).toHaveTextContent(/transition/i);
  });

  it('keeps correlated controls read-only when capabilities are explicitly unverified', () => {
    // The capability gate must hold even when everything else (release mode,
    // item states) would allow submission — this is the pre-flip contract,
    // evaluated by the server presentation fixture.
    setItems({
      OverrideSwitch: 'OFF',
      Dish_Washer_Power: 'OFF',
      Goat_Plugs_Outlet2_Switch: 'OFF',
      SouthOutlet_Outlet2_Switch: 'OFF',
    });
    setProviders({});
    renderControls({
      props: {
        releaseMode: 'full',
        capabilities: {
          'feeder-request-v1': false,
          'greywater-request-v1': false,
          'night-load-owner-v1': false,
        },
      },
    });

    expect(screen.getByRole('button', { name: /Night Load Override/i })).toBeDisabled();
    expect(screen.getByRole('button', { name: /Feed once/i })).toBeDisabled();
    expect(screen.getByRole('button', { name: /Request circulation/i })).toBeDisabled();
  });
});

describe('catalog-wide disabled mode submission protection', () => {
  beforeEach(reset);
  afterEach(() => { cleanup(); vi.useRealTimers(); });
  it.each(Object.entries(CONTROL_CATALOG).flatMap(([id, control]) =>
    ['maintenance', 'unknown'].map(mode => [id, mode, control]),
  ))('%s cannot submit after a completed hold in %s mode', async (_id, mode, control) => {
    setItems({ OverrideSwitch: 'OFF', [control.stateItem]: 'OFF' });
    renderToggle({ props: { control, releaseMode: mode, providerStatus: { status: 'ONLINE' }, capabilities: { [control.capability]: true } } });
    const button = screen.getByRole('button', { name: name => name.includes(control.label) });
    expect(button).toBeDisabled();
    button.dispatchEvent(pointer('pointerdown')); await vi.advanceTimersByTimeAsync(1200);
    button.dispatchEvent(pointer('pointerup')); await fireEvent.click(button);
    expect(mocks.submitInteraction).not.toHaveBeenCalled();
  });
});
