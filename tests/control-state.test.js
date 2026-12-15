import { describe, expect, it } from 'vitest';
import {
  CONTROL_PHASES,
  deriveControlState,
  outcomePresentation,
} from '../src/lib/controls/controlState.js';
import { CONTROL_CATALOG } from '../src/lib/controls/catalog.js';

const live = {
  connection: 'live',
  releaseMode: 'safe-compat',
  providerOnline: {},
  capabilities: {},
  items: {},
};

describe('deriveControlState', () => {
  it.each([
    ['missing', undefined],
    ['null', null],
    ['NULL', 'NULL'],
    ['UNDEF', 'UNDEF'],
    ['empty', ''],
    ['unknown', 'MAYBE'],
  ])('renders %s as unavailable, disabled, and never OFF', (_name, value) => {
    const state = deriveControlState(CONTROL_CATALOG.circadian, {
      ...live,
      items: { LivingRoomCircadian_Enable: value },
    });

    expect(state).toMatchObject({
      phase: 'unavailable',
      enabled: false,
      value: null,
      valueLabel: 'Unavailable',
    });
    expect(state.valueLabel).not.toBe('OFF');
  });

  it('inherits the build mode when the context omits it and defaults to read-only in an unconfigured build', () => {
    const state = deriveControlState(CONTROL_CATALOG.circadian, {
      connection: 'live',
      items: {
        LivingRoomCircadian_Enable: 'OFF',
        LivingRoomCircadian_LastResult: 'ok',
      },
    });

    // Compare with the requested build, independently of the control's mode resolver.
    const enabled = ['safe-compat', 'full'].includes(process.env.RELEASE_MODE);
    expect(state).toMatchObject({
      phase: 'confirmed',
      enabled,
      value: 'OFF',
      valueLabel: 'OFF',
      reason: enabled ? '' : 'Maintenance release — commands unavailable',
    });
  });

  it.each(['maintenance', 'unknown', 'development', null, ''])('fails virtual policy closed in release mode %s', (releaseMode) => {
    const state = deriveControlState(CONTROL_CATALOG.circadian, {
      connection: 'live',
      releaseMode,
      items: {
        LivingRoomCircadian_Enable: 'ON',
        LivingRoomCircadian_LastResult: 'ok',
      },
    });

    expect(state).toMatchObject({
      enabled: false,
      value: 'ON',
      reason: 'Maintenance release — commands unavailable',
    });
  });

  it('fails closed while openHAB is offline even with a binary value', () => {
    const state = deriveControlState(CONTROL_CATALOG.circadian, {
      ...live,
      connection: 'offline',
      items: { LivingRoomCircadian_Enable: 'OFF' },
    });

    expect(state).toMatchObject({
      phase: 'unavailable',
      enabled: false,
      valueLabel: 'Unavailable',
      reason: 'openHAB unavailable',
    });
  });

  it('requires explicit provider health for a physical binary control', () => {
    const item = CONTROL_CATALOG.skylights.stateItem;
    const unknownHealth = deriveControlState(CONTROL_CATALOG.skylights, {
      ...live,
      items: { [item]: 'OFF' },
    });
    const online = deriveControlState(CONTROL_CATALOG.skylights, {
      ...live,
      items: { [item]: 'OFF' },
      providerOnline: { [item]: { status: 'ONLINE' } },
    });

    expect(unknownHealth).toMatchObject({
      enabled: false,
      valueLabel: 'Unavailable',
      reason: 'Provider Thing status unavailable — read-only',
    });
    expect(online).toMatchObject({
      enabled: true,
      value: 'OFF',
      valueLabel: 'OFF',
    });
  });

  it('accepts only a structured ONLINE Thing status for a physical binary', () => {
    const item = CONTROL_CATALOG.skylights.stateItem;
    const online = deriveControlState(CONTROL_CATALOG.skylights, {
      ...live,
      items: { [item]: 'OFF' },
      providerOnline: {
        [item]: { status: 'ONLINE', statusDetail: 'NONE' },
      },
    });
    const offline = deriveControlState(CONTROL_CATALOG.skylights, {
      ...live,
      items: { [item]: 'OFF' },
      providerOnline: {
        [item]: {
          status: 'OFFLINE',
          statusDetail: 'COMMUNICATION_ERROR',
          description: 'No route to host',
        },
      },
    });

    expect(online).toMatchObject({
      enabled: true,
      value: 'OFF',
      valueLabel: 'OFF',
    });
    expect(offline).toMatchObject({
      enabled: false,
      valueLabel: 'Unavailable',
      reason: 'Provider OFFLINE — read-only',
      detail: 'No route to host',
    });
  });

  it('keeps circadian policy operable while reporting execution health separately', () => {
    const state = deriveControlState(CONTROL_CATALOG.circadian, {
      ...live,
      items: {
        LivingRoomCircadian_Enable: 'ON',
        LivingRoomCircadian_LastResult: 'skip-backoff living room 1',
      },
    });

    expect(state).toMatchObject({
      enabled: true,
      value: 'ON',
      valueLabel: 'ON',
      healthLabel: 'Degraded',
    });
    expect(state.detail).toContain('skip-backoff');
  });

  it.each([
    ['ON', false, 'Owned by Night Load Override'],
    [undefined, false, 'Override status unavailable — read-only'],
    ['OFF', true, 'Night Load Override transition in progress'],
  ])('fails an owned load closed for override=%s transitioning=%s', (
    overrideState,
    ownerTransitioning,
    reason,
  ) => {
    const state = deriveControlState(CONTROL_CATALOG.dishwasher, {
      ...live,
      capabilities: { 'night-load-owner-v1': true },
      items: {
        Dish_Washer_Power: 'OFF',
        OverrideSwitch: overrideState,
      },
      providerOnline: { Dish_Washer_Power: { status: 'ONLINE' } },
      ownerTransitioning,
    });

    expect(state).toMatchObject({
      enabled: false,
      reason,
    });
  });

  it('keeps owned loads status-only until correlated owner resources are verified', () => {
    const state = deriveControlState(CONTROL_CATALOG.shureflo, {
      ...live,
      items: {
        ShurefloPump_Power: 'OFF',
        OverrideSwitch: 'OFF',
      },
      providerOnline: { ShurefloPump_Power: { status: 'ONLINE' } },
    });

    expect(state).toMatchObject({
      enabled: false,
      reason: 'Owner request channel unavailable — status only',
    });
  });

  it('enables an owned load once the owner capability is verified, provider is ONLINE, and the owner is idle', () => {
    const state = deriveControlState(CONTROL_CATALOG.shureflo, {
      ...live,
      releaseMode: 'full',
      capabilities: { 'night-load-owner-v1': true },
      items: {
        ShurefloPump_Power: 'OFF',
        OverrideSwitch: 'OFF',
      },
      providerOnline: { ShurefloPump_Power: { status: 'ONLINE' } },
    });

    expect(state).toMatchObject({ enabled: true, value: 'OFF', valueLabel: 'OFF' });
  });

  it('keeps an owned load status-only while the owner is busy even with the capability verified', () => {
    const state = deriveControlState(CONTROL_CATALOG.shureflo, {
      ...live,
      releaseMode: 'full',
      capabilities: { 'night-load-owner-v1': true },
      items: {
        ShurefloPump_Power: 'OFF',
        OverrideSwitch: 'OFF',
      },
      providerOnline: { ShurefloPump_Power: { status: 'ONLINE' } },
      ownerBusy: true,
    });

    expect(state.enabled).toBe(false);
    expect(state.reason).toMatch(/owner busy/i);
  });

  it('enables the feeder action when verified with the actuator provider ONLINE', () => {
    const state = deriveControlState(CONTROL_CATALOG.feedOnce, {
      ...live,
      releaseMode: 'full',
      capabilities: { 'feeder-request-v1': true },
      items: { Goat_Plugs_Outlet2_Switch: 'OFF' },
      providerOnline: { Goat_Plugs_Outlet2_Switch: { status: 'ONLINE' } },
    });

    expect(state).toMatchObject({ enabled: true, value: 'OFF' });
  });

  it('enables the greywater request when verified with the pump provider ONLINE', () => {
    const state = deriveControlState(CONTROL_CATALOG.circulation, {
      ...live,
      releaseMode: 'full',
      capabilities: { 'greywater-request-v1': true },
      items: { SouthOutlet_Outlet2_Switch: 'OFF' },
      providerOnline: { SouthOutlet_Outlet2_Switch: { status: 'ONLINE' } },
    });

    expect(state).toMatchObject({ enabled: true, value: 'OFF' });
  });

  it('enables the override policy without any provider Thing gate', () => {
    const state = deriveControlState(CONTROL_CATALOG.override, {
      ...live,
      releaseMode: 'full',
      capabilities: { 'night-load-owner-v1': true },
      items: { OverrideSwitch: 'OFF' },
    });

    expect(state).toMatchObject({ enabled: true, value: 'OFF' });
  });

  it('keeps the feeder action status-only when its actuator provider is not ONLINE', () => {
    const state = deriveControlState(CONTROL_CATALOG.feedOnce, {
      ...live,
      releaseMode: 'full',
      capabilities: { 'feeder-request-v1': true },
      items: { Goat_Plugs_Outlet2_Switch: 'OFF' },
      providerOnline: {
        Goat_Plugs_Outlet2_Switch: { status: 'OFFLINE', statusDetail: 'COMMUNICATION_ERROR' },
      },
    });

    expect(state.enabled).toBe(false);
    expect(state.reason).toMatch(/provider offline/i);
  });

  it('keeps Goat Cam operable while the override is ON (override-independent)', () => {
    // Operator instruction 2026-07-26: the goat cam operates independent of
    // the night-load override. The override no longer owns it (matrices
    // decoupled 2026-07-22), so its tile must not lock at night; the
    // FeederOverride coupling detail still shows.
    const state = deriveControlState(CONTROL_CATALOG.goatCam, {
      ...live,
      capabilities: { 'night-load-owner-v1': true },
      items: {
        Goat_Plugs_Outlet1_Switch: 'OFF',
        FeederOverride: 'ON',
        OverrideSwitch: 'ON',
      },
      providerOnline: { Goat_Plugs_Outlet1_Switch: { status: 'ONLINE' } },
    });

    expect(state.detail).toBe('Feeder policy override ON');
    expect(state.enabled).toBe(true);
  });

  it('keeps Goat Cam operable even when override status is unavailable', () => {
    const state = deriveControlState(CONTROL_CATALOG.goatCam, {
      ...live,
      capabilities: { 'night-load-owner-v1': true },
      items: {
        Goat_Plugs_Outlet1_Switch: 'ON',
        FeederOverride: 'OFF',
        OverrideSwitch: 'NULL',
      },
      providerOnline: { Goat_Plugs_Outlet1_Switch: { status: 'ONLINE' } },
    });

    expect(state.enabled).toBe(true);
    expect(state.detail).toBe('Feeder policy override OFF');
  });

  it.each([
    ['feedOnce', 'Feeder request channel unavailable — actuator status only'],
    ['circulation', 'Circulation request channel unavailable — actuator status only'],
    ['override', 'Owner request channel unavailable — status only'],
  ])('keeps %s read-only before correlated resources exist', (id, reason) => {
    const control = CONTROL_CATALOG[id];
    const state = deriveControlState(control, {
      ...live,
      items: { [control.stateItem]: 'OFF' },
    });

    expect(state).toMatchObject({ enabled: false, reason });
  });
});

describe('submission presentation', () => {
  it('exposes every required command phase without conflating unknown and error', () => {
    expect(CONTROL_PHASES).toEqual([
      'confirmed',
      'unavailable',
      'holding',
      'pending',
      'accepted',
      'error',
      'unknown',
    ]);
    expect(outcomePresentation('pending').label).toBe('Sending…');
    expect(outcomePresentation('accepted').label).toBe('Accepted');
    expect(outcomePresentation('error').label).toBe('Failed');
    expect(outcomePresentation('unknown').label).toBe('Outcome unknown');
  });
});

describe('circadian execution health', () => {
  it.each([
    [`healthy checkedAt=${new Date().toISOString()} target=4500K living room 1=skip-off`, 'Healthy'],
    ['elev=25 target=4500K living room 1=skip-off', 'Health unavailable'],
    ['disabled', 'Disabled'],
    ['elev=25 target=4500K living room 1=temp-exc', 'Degraded'],
    ['elev=25 target=4500K living room 1=state-unknown', 'Degraded'],
    ['unavailable: astro-stale', 'Health unavailable'],
  ])('renders %s as %s', (result, expected) => {
    const state = deriveControlState(CONTROL_CATALOG.circadian, {
      ...live, items: {LivingRoomCircadian_Enable:'ON',LivingRoomCircadian_LastResult:result},
    });
    expect(state.healthLabel).toBe(expected);
    expect(state.enabled).toBe(true);
  });
});


describe('circadian health freshness', () => {
  it('does not claim a restored historical successful run is currently healthy', () => {
    const state = deriveControlState(CONTROL_CATALOG.circadian, {
      ...live, items: {LivingRoomCircadian_Enable:'ON',LivingRoomCircadian_LastResult:'healthy checkedAt=2020-01-01T00:00:00Z target=4500K'},
    });
    expect(state.healthLabel).toBe('Health unavailable');
  });
  it('accepts a recent device-verified health receipt', () => {
    const state = deriveControlState(CONTROL_CATALOG.circadian, {
      ...live, items: {LivingRoomCircadian_Enable:'ON',LivingRoomCircadian_LastResult:`healthy checkedAt=${new Date().toISOString()} target=4500K`},
    });
    expect(state.healthLabel).toBe('Healthy');
  });
});

describe('catalog-wide release policy', () => {
  it.each(Object.entries(CONTROL_CATALOG).flatMap(([id, control]) =>
    ['maintenance', 'unknown', 'safe-compat', 'full'].map(mode => [id, mode, control]),
  ))('%s agrees with proxy admission in %s', (_id, mode, control) => {
    const state = deriveControlState(control, {
      connection: 'live', releaseMode: mode,
      items: { OverrideSwitch: 'OFF', [control.stateItem]: 'OFF' },
      providerOnline: { [control.stateItem]: { status: 'ONLINE' } },
      capabilities: { [control.capability]: true },
    });
    expect(state.enabled).toBe(['safe-compat', 'full'].includes(mode));
  });
});
