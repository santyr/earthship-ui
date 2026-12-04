const PROVIDER_THINGS = Object.freeze({
  skylights: 'nanoleaf:controller:0AD943B5EF9A',
  dishwasher: 'tplinksmarthome:hs103:a34b4957dc',
  shureflo: 'tplinksmarthome:hs103:08482dd378',
  goat: 'tplinksmarthome:ep40:3cb500a208',
  circulation: 'tplinksmarthome:kp200:7BD449',
});

const directBinary = (label, stateItem, extra = {}) => ({
  label,
  kind: 'binary',
  activationMode: 'tap',
  stateItem,
  commandItem: stateItem,
  requiresProviderHealth: true,
  ...extra,
});

const ownedBinary = (label, stateItem, device, extra = {}) => ({
  label,
  kind: 'owned-binary',
  stateItem,
  device,
  requestItem: 'NightLoadDevice_Request',
  resultItem: 'NightLoadDevice_Result',
  capability: 'night-load-owner-v1',
  requiresProviderHealth: true,
  ...extra,
});

export const CONTROL_CATALOG = Object.freeze({
  skylights: directBinary('Skylights (all 3)', 'LivingRoom_Skylights_Switch', { providerThingUid: PROVIDER_THINGS.skylights }),
  circadian: {
    label: 'Circadian',
    kind: 'binary-policy',
    stateItem: 'LivingRoomCircadian_Enable',
    commandItem: 'LivingRoomCircadian_Enable',
    healthItem: 'LivingRoomCircadian_LastResult',
  },
  dishwasher: ownedBinary('Dishwasher', 'Dish_Washer_Power', 'dishwasher', {
    providerThingUid: PROVIDER_THINGS.dishwasher,
  }),
  shureflo: ownedBinary('Cistern Pump', 'ShurefloPump_Power', 'shureflo', {
    providerThingUid: PROVIDER_THINGS.shureflo,
  }),
  goatCam: ownedBinary('Goat Cam', 'Goat_Plugs_Outlet1_Switch', 'goat-cam', {
    couplingItem: 'FeederOverride',
    providerThingUid: PROVIDER_THINGS.goat,
    // Operator instruction 2026-07-26: the cam operates independent of the
    // night-load override. The override stopped commanding it 2026-07-22, so
    // OverrideSwitch state must not gate this tile (rule-side exemption in
    // openhab/rules/night-load-owner.js is the enforcing counterpart).
    overrideIndependent: true,
  }),
  feederOverride: {
    label: 'Feeder Override',
    kind: 'binary-policy',
    stateItem: 'FeederOverride',
    commandItem: 'FeederOverride',
    ticketOnly: true,
    stateDetails: { ON: 'Blocks automatic feeding' },
  },
  feedOnce: {
    label: 'Feed once',
    kind: 'action',
    stateItem: 'Goat_Plugs_Outlet2_Switch',
    providerThingUid: PROVIDER_THINGS.goat,
    requestItem: 'GoatFeeder_ManualRequest',
    resultItem: 'GoatFeeder_ManualResult',
    capability: 'feeder-request-v1',
  },
  circulation: {
    label: 'Request circulation',
    kind: 'safety-request',
    stateItem: 'SouthOutlet_Outlet2_Switch',
    providerThingUid: PROVIDER_THINGS.circulation,
    requestItem: 'SouthOutlet_ManualRequest',
    resultItem: 'SouthOutlet_ManualResult',
    capability: 'greywater-request-v1',
  },
  override: {
    label: 'Night Load Override',
    kind: 'policy-status',
    stateItem: 'OverrideSwitch',
    requestItem: 'NightLoadOverride_Request',
    resultItem: 'NightLoadOverride_Result',
    capability: 'night-load-owner-v1',
  },
});

export const UNSAFE_DIRECT_COMMAND_ITEMS = Object.freeze([
  'Goat_Plugs_Outlet2_Switch',
  'SouthOutlet_Outlet2_Switch',
  'OverrideSwitch',
  'Dish_Washer_Power',
  'ShurefloPump_Power',
  'Goat_Plugs_Outlet1_Switch',
]);

export function commandTargetFor(control) {
  if (!control?.commandItem) return null;
  if (!['binary', 'binary-policy'].includes(control.kind)) return null;
  if (UNSAFE_DIRECT_COMMAND_ITEMS.includes(control.commandItem)) return null;
  return control.commandItem;
}

export const DIRECT_COMMAND_ITEMS = Object.freeze(
  Object.values(CONTROL_CATALOG)
    .map(commandTargetFor)
    .filter(Boolean),
);

export const TICKET_ONLY_COMMAND_ITEMS = Object.freeze(
  Object.values(CONTROL_CATALOG)
    .filter(control => control.ticketOnly)
    .map(commandTargetFor)
    .filter(Boolean),
);

export const CORRELATED_KINDS = Object.freeze([
  'owned-binary',
  'action',
  'safety-request',
  'policy-status',
]);

// The String request items a correlated control POSTs to. Exactly the four
// owner request channels — never a *_Result or actuator item. proxyPolicy.js
// (and requestClient.js) consume this to widen the same-origin POST allowlist.
export const REQUEST_POST_ITEMS = Object.freeze([
  ...new Set(
    Object.values(CONTROL_CATALOG)
      .filter((control) => CORRELATED_KINDS.includes(control.kind) && control.requestItem)
      .map((control) => control.requestItem),
  ),
]);

export function controlIdFor(control) {
  if (!control) return null;
  for (const [id, entry] of Object.entries(CONTROL_CATALOG)) {
    if (entry === control) return id;
  }
  return control.stateItem ?? null;
}

export function isCorrelatedControl(control) {
  return Boolean(control && CORRELATED_KINDS.includes(control.kind) && control.requestItem);
}

export function activationModeFor(control) {
  return control?.activationMode === 'tap' ? 'tap' : 'hold';
}

export function validateControlCatalog() {
  const errors = [];
  const required = ['label', 'kind', 'stateItem'];

  for (const [id, control] of Object.entries(CONTROL_CATALOG)) {
    for (const field of required) {
      if (!control[field]) errors.push(`${id}: missing ${field}`);
    }
    const target = commandTargetFor(control);
    if (target && UNSAFE_DIRECT_COMMAND_ITEMS.includes(target)) {
      errors.push(`${id}: unsafe direct target ${target}`);
    }
    if (
      ['owned-binary', 'action', 'safety-request', 'policy-status'].includes(control.kind)
      && (!control.requestItem || !control.resultItem || !control.capability)
    ) {
      errors.push(`${id}: correlated request contract incomplete`);
    }
  }

  return errors;
}

export function controlById(id) {
  return CONTROL_CATALOG[id] ?? null;
}
