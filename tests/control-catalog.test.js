import { describe, expect, it } from 'vitest';
import {
  CONTROL_CATALOG,
  DIRECT_COMMAND_ITEMS,
  UNSAFE_DIRECT_COMMAND_ITEMS,
  TICKET_ONLY_COMMAND_ITEMS,
  activationModeFor,
  commandTargetFor,
  validateControlCatalog,
} from '../src/lib/controls/catalog.js';

describe('control catalog', () => {
  it('models every visible control with an explicit kind and truthful label', () => {
    expect(Object.fromEntries(
      Object.entries(CONTROL_CATALOG).map(([id, control]) => [
        id,
        [control.label, control.kind, control.stateItem],
      ]),
    )).toEqual({
      skylights: ['Skylights (all 3)', 'binary', 'LivingRoom_Skylights_Switch'],
      circadian: ['Circadian', 'binary-policy', 'LivingRoomCircadian_Enable'],
      dishwasher: ['Dishwasher', 'owned-binary', 'Dish_Washer_Power'],
      shureflo: ['Cistern Pump', 'owned-binary', 'ShurefloPump_Power'],
      goatCam: ['Goat Cam', 'owned-binary', 'Goat_Plugs_Outlet1_Switch'],
      feederOverride: ['Feeder Override', 'binary-policy', 'FeederOverride'],
      feedOnce: ['Feed once', 'action', 'Goat_Plugs_Outlet2_Switch'],
      circulation: ['Request circulation', 'safety-request', 'SouthOutlet_Outlet2_Switch'],
      override: ['Night Load Override', 'policy-status', 'OverrideSwitch'],
    });
  });

  it('records the verified provider Thing for every physical control state', () => {
    expect(Object.fromEntries(
      Object.entries(CONTROL_CATALOG)
        .filter(([, control]) => control.providerThingUid)
        .map(([id, control]) => [id, control.providerThingUid]),
    )).toEqual({
      skylights: 'nanoleaf:controller:0AD943B5EF9A',
      dishwasher: 'tplinksmarthome:hs103:a34b4957dc',
      shureflo: 'tplinksmarthome:hs103:08482dd378',
      goatCam: 'tplinksmarthome:ep40:3cb500a208',
      feedOnce: 'tplinksmarthome:ep40:3cb500a208',
      circulation: 'tplinksmarthome:kp200:7BD449',
    });
  });

  it('uses tap activation only for direct living-room lights', () => {
    expect(Object.fromEntries(
      Object.entries(CONTROL_CATALOG)
        .map(([id, control]) => [id, activationModeFor(control)]),
    )).toEqual({
      skylights: 'tap',
      circadian: 'hold',
      dishwasher: 'hold',
      shureflo: 'hold',
      goatCam: 'hold',
      feederOverride: 'hold',
      feedOnce: 'hold',
      circulation: 'hold',
      override: 'hold',
    });
  });

  it('keeps feeder, greywater, override, and owned-load actuators out of direct command paths', () => {
    expect(UNSAFE_DIRECT_COMMAND_ITEMS).toEqual(expect.arrayContaining([
      'Goat_Plugs_Outlet2_Switch',
      'SouthOutlet_Outlet2_Switch',
      'OverrideSwitch',
      'Dish_Washer_Power',
      'ShurefloPump_Power',
      'Goat_Plugs_Outlet1_Switch',
    ]));

    expect(DIRECT_COMMAND_ITEMS).toEqual([
      'LivingRoom_Skylights_Switch',
      'LivingRoomCircadian_Enable',
      'FeederOverride',
    ]);
    expect(TICKET_ONLY_COMMAND_ITEMS).toEqual(['FeederOverride']);
    expect(DIRECT_COMMAND_ITEMS.filter(item => UNSAFE_DIRECT_COMMAND_ITEMS.includes(item))).toEqual([]);

    for (const control of Object.values(CONTROL_CATALOG)) {
      const target = commandTargetFor(control);
      if (UNSAFE_DIRECT_COMMAND_ITEMS.includes(control.stateItem)) {
        expect(target).toBeNull();
      }
    }
  });

  it('records future correlated resources without enabling them prematurely', () => {
    expect(CONTROL_CATALOG.feedOnce).toMatchObject({
      requestItem: 'GoatFeeder_ManualRequest',
      resultItem: 'GoatFeeder_ManualResult',
      capability: 'feeder-request-v1',
    });
    expect(CONTROL_CATALOG.circulation).toMatchObject({
      requestItem: 'SouthOutlet_ManualRequest',
      resultItem: 'SouthOutlet_ManualResult',
      capability: 'greywater-request-v1',
    });
    expect(CONTROL_CATALOG.override).toMatchObject({
      requestItem: 'NightLoadOverride_Request',
      resultItem: 'NightLoadOverride_Result',
      capability: 'night-load-owner-v1',
    });
    expect(CONTROL_CATALOG.dishwasher.requestItem).toBe('NightLoadDevice_Request');
    expect(CONTROL_CATALOG.goatCam.resultItem).toBe('NightLoadDevice_Result');
  });

  it('passes its declarative safety validation', () => {
    expect(validateControlCatalog()).toEqual([]);
  });
});
