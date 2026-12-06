// Bounded presentation migration; this module has no transport or Item authority.
import { createHash } from 'node:crypto';
import { isDeepStrictEqual } from 'node:util';

export const SOLAR_DIAGNOSTIC_TRENDS_WRAPPER = '/static/household-shared-solar-trends.html';
const trendCards = new Map([
  ['BMS_SOC', '2c38a6b991a6796d445ece9197b0612d827a82ce37d87e93ab0ddc20f32e8bc2'],
  ['DCData_Voltage', '990b03c4689af017ac888b60cb8ffddc801e5e98e823a66c856893f0e4bd97bc'],
  ['DCData_Current', 'd18438b3c93c14468379a64013323cde3f693257c0bafdddb2fba2ad27ade0af'],
  ['BMS_Temperature', '9005e578db29b173f90fd895705d5cf476d4acf3634a4c1793a314008aa08b0f'],
  ['BMS_Capacity_Remaining_Ah', '2a46c421f0c5fc1cd89ae408fd25ee57a271f974d496de32eaf03b1130868c0f'],
  ['MPPT60_PV_Power', '7bf89fd7a708d30f2ba6cfed175a1c0ed7543ab6a0b25177e3dd763e47e017dc'],
  ['MPPT60_DC_OutputPower', '5a5b0707ba8d75cf70c02c31651a8e1e64dfc9abe0cba09fa12cecfdd6b3064b'],
  ['ConextGateway_ACPowerValue', '27fb8259fcd45b1cca494d90f6803e4a175a31e46c62ab8e49816f28d8ff02a3'],
]);

function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (!value || typeof value !== 'object') return value;
  return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
}

export function migrateSolarDiagnosticTrends(original) {
  if (original?.uid !== 'page_a7cb064d99' || Buffer.byteLength(JSON.stringify(original)) > 65536) {
    throw Error('Identified bounded Solar page required');
  }
  const component = structuredClone(original), blocks = component.slots?.default;
  if (!Array.isArray(blocks) || !isDeepStrictEqual(blocks.map(block => block.config?.title), ['Battery', 'Solar Production', 'Inverter / AC'])) {
    throw Error('Unrecognized Solar diagnostic blocks');
  }
  const seen = new Set();
  function visit(node) {
    const item = node?.config?.trendItem;
    if (item) {
      if (seen.has(item) || createHash('sha256').update(JSON.stringify(canonical(node))).digest('hex') !== trendCards.get(item)) {
        throw Error('Unrecognized Solar trend card');
      }
      seen.add(item);
      delete node.config.trendItem;
    }
    for (const child of node?.slots?.default ?? []) visit(child);
  }
  for (const block of blocks) visit(block);
  if (seen.size !== trendCards.size) throw Error('Incomplete Solar trend card set');
  blocks.push({ component: 'oh-block', config: { title: 'Recorded trends' }, slots: { default: [
    { component: 'oh-grid-row', config: {}, slots: { default: [
      { component: 'oh-grid-col', config: {}, slots: { default: [
        { component: 'oh-webframe-card', config: { src: SOLAR_DIAGNOSTIC_TRENDS_WRAPPER, height: 240, borders: false } },
      ] } },
    ] } },
  ] } });
  return { component };
}

const batteryLabelCards = new Map([
  ['State of Charge', '35ebebc20628c7253193425c5c80d4dc6c3c3635575c1b4e1414466646825de1'],
  ['Battery Temperature', 'f1b2400e9b638060eb682050348aac512094a4e22db0e690f56e03ed90ae3230'],
  ['Remaining Capacity', '9f5dfeb511b8bf820f5c86613493c91ac6ae0a2612716d106be51b2c7d6eff08'],
  ['BMS Health', '79c1054de854c204d3de83681a4754d264283ac59a5884c656c4d337bc59fe9e'],
]);

export function migrateSolarBatteryLabels(original) {
  if (original?.uid !== 'page_a7cb064d99' || Buffer.byteLength(JSON.stringify(original)) > 65536) {
    throw Error('Identified bounded Solar page required');
  }
  const component = structuredClone(original);
  const block = component.slots?.default?.[0];
  const frame = component.slots?.default?.at(-1)?.slots?.default?.[0]?.slots?.default?.[0]?.slots?.default?.[0];
  if (block?.config?.title !== 'Battery' || frame?.config?.src !== SOLAR_DIAGNOSTIC_TRENDS_WRAPPER) {
    throw Error('Recorded Solar trends frame and battery block required');
  }
  const cards = block.slots.default.flatMap(row => row.slots?.default ?? []).flatMap(column => column.slots?.default ?? []);
  for (const [title, hash] of batteryLabelCards) {
    const matches = cards.filter(card => card.config?.title === title);
    if (matches.length !== 1 || createHash('sha256').update(JSON.stringify(canonical(matches[0]))).digest('hex') !== hash) {
      throw Error('Unrecognized Solar battery label card');
    }
    const { action, actionAnalyzerItems, icon, item, noBorder, noShadow } = matches[0].config;
    matches[0].config = { title, action, actionAnalyzerItems, icon, item, noBorder, noShadow,
      label: action === 'analyzer' ? 'View history' : '=items.BMS_Comms_Status.state' };
  }
  frame.config.height = 310;
  return { component };
}

const nativeTelemetryCards = new Map([
  ['PV Power', '180049c5e32e41252ca988b6b057be273a3d85099fd6322c583df8674dc66db2'],
  ['PV Input', 'c2a55133e207848dd9dd8b1d2fae11e03f0671e0efb7b7b6be0097a316ea0777'],
  ['MPPT Output', 'eadb1f6c6ebb5d56283ed89af39881c32e3bb00435b36efa99714abc93eedb78'],
  ['PV Today', 'dde8ebb06b5ce6c2affbd29ece6787c7328aeeb81675491d2cb2d574d1f98402'],
  ['PV Week', '77046ec1127d2c872a87d647a5be5635670139d1bf6d8ae99fe849d238490e87'],
  ['To Battery Today', 'c173c8e73725007b776def83bdca5797082eefc7c64818aed117642361f86db7'],
  ['Lifetime', '868e25565409a5ce3557132f72f57f856c88350056f2ecd7d900e320aa42f530'],
  ['AC Load', 'cb66428d403527831b3b14cb8ba2e563f3ffe38e25c6a83a8b52b1506cb5114d'],
  ['Phase A', '7e066599036af7458d0dd657085a11109152d3be73e37b884d5b869c3b112786'],
  ['Phase B', '13cee6d64edf9ba1eb90f705fe2d81c129826a73e317d691697b86d9f0077ec7'],
  ['Inverter Temps', '04f743f9f1502bc2b23cc759d8481f066ea53ec197a0e40fcac801a5de8955bd'],
]);

export function migrateSolarNativeTelemetry(original) {
  if (original?.uid !== 'page_a7cb064d99' || Buffer.byteLength(JSON.stringify(original)) > 65536) {
    throw Error('Identified bounded Solar page required');
  }
  const component = structuredClone(original), blocks = component.slots?.default;
  const titles = ['Battery', 'Solar Production', 'Inverter / AC', 'Recorded trends'];
  const frame = blocks?.[3]?.slots?.default?.[0]?.slots?.default?.[0]?.slots?.default?.[0];
  if (!Array.isArray(blocks) || !isDeepStrictEqual(blocks.map(block => block.config?.title), titles)
    || frame?.config?.src !== SOLAR_DIAGNOSTIC_TRENDS_WRAPPER || frame?.config.height !== 310) {
    throw Error('Prepared Solar trends and battery labels required');
  }
  const seen = new Set();
  function visit(card) {
    const title = card.config?.title;
    if (nativeTelemetryCards.has(title)) {
      if (seen.has(title) || createHash('sha256').update(JSON.stringify(canonical(card))).digest('hex') !== nativeTelemetryCards.get(title)) {
        throw Error('Unrecognized Solar telemetry card');
      }
      const { action, actionAnalyzerItems, icon, item, noBorder, noShadow } = card.config;
      card.config = { title, action, actionAnalyzerItems, icon, item, noBorder, noShadow, label: 'View history' };
      seen.add(title);
    }
    for (const child of card.slots?.default ?? []) visit(child);
  }
  for (const block of blocks.slice(1, 3)) visit(block);
  if (seen.size !== nativeTelemetryCards.size) throw Error('Incomplete Solar telemetry card set');
  frame.config.height = 560;
  return { component };
}

const batteryDiagnosticCards = new Map([
  ['Bank Voltage', 'c7f6847d46c23e4ed6a34fc321665dc21eeda71ef42bf91b8d998590a7931452'],
  ['Battery Current', 'f345152777e5cf1f679798bce93291ff02f1df8bca165a53a26e58292dc9e55f'],
  ['Charger', '05f595ee6ab23fb4199f2c018242894c943b1cbfe6944883b2f4eb3f22ecea45'],
  ['Telemetry', '444f3601f2807febfc6965c509c891d10468f056bbdb2825f7587e76f9af5f73'],
  ['Cycle Count', '5007dfbe42eeecefa7dd27fd79758367f7fd3ed34c2a186cfd253a23d1ed3df6'],
]);

export function migrateSolarBatteryDiagnostics(original) {
  if (original?.uid !== 'page_a7cb064d99' || Buffer.byteLength(JSON.stringify(original)) > 65536) {
    throw Error('Identified bounded Solar page required');
  }
  const component = structuredClone(original);
  const [battery, , , trends] = component.slots?.default ?? [];
  const frame = trends?.slots?.default?.[0]?.slots?.default?.[0]?.slots?.default?.[0];
  if (battery?.config?.title !== 'Battery' || frame?.config?.src !== SOLAR_DIAGNOSTIC_TRENDS_WRAPPER || frame.config.height !== 560) {
    throw Error('Existing prepared Solar diagnostics required');
  }
  const seen = new Set();
  for (const row of battery.slots.default) {
    row.slots.default = row.slots.default.filter(column => {
      const card = column.slots?.default?.[0];
      const title = card?.config?.title;
      const expected = batteryDiagnosticCards.get(title);
      if (!expected) return true;
      const digest = createHash('sha256').update(JSON.stringify(canonical(card))).digest('hex');
      if (column.component !== 'oh-grid-col' || !isDeepStrictEqual(column.config, {}) || column.slots.default.length !== 1 ||
        seen.has(title) || digest !== expected) throw Error('Unrecognized Solar battery diagnostic card');
      seen.add(title);
      const { action, actionAnalyzerItems, icon, item, noBorder, noShadow } = card.config;
      if (action !== 'analyzer') return false;
      card.config = { title, action, actionAnalyzerItems, icon, item, noBorder, noShadow, label: 'View history' };
      return true;
    });
  }
  if (seen.size !== batteryDiagnosticCards.size) throw Error('Incomplete Solar battery diagnostics');
  frame.config.height = 620;
  return { component };
}

const LEGACY = ['Predicted_PV_Today_kWh', 'Predicted_SoC_Trough_Tomorrow'];
export const SHARED_SUMMARY_WRAPPER = '/static/household-shared-forecast.html';
export function buildSharedSolarView(original, {summaryUrl = SHARED_SUMMARY_WRAPPER} = {}) {
  if (original?.uid !== 'page_a7cb064d99' || JSON.stringify(original).length > 65536) throw Error('Identified bounded Solar page required');
  if (summaryUrl !== SHARED_SUMMARY_WRAPPER) throw Error('Fixed same-host summary wrapper required');
  const component = structuredClone(original);
  let changed = 0;
  function visit(value) {
    if (!value || typeof value !== 'object') return;
    for (const child of Object.values(value)) {
      if (!Array.isArray(child)) { if (child && typeof child === 'object') visit(child); continue; }
      for (let i = 0; i < child.length; i++) {
        const row = child[i], cols = row?.component === 'oh-grid-row' ? row.slots?.default : null;
        if (Array.isArray(cols)) {
          const targets = cols.filter(col => col?.slots?.default?.some(card => LEGACY.includes(card.config?.item)));
          if (targets.length) {
            if (targets.length !== 2 || targets.some(col => col.component !== 'oh-grid-col' || col.slots.default.length !== 1 || col.slots.default[0].component !== 'oh-label-card') || new Set(targets.map(col => col.slots.default[0].config.item)).size !== 2) throw Error('Expected two forecast-only columns required');
            row.slots.default = cols.filter(col => !targets.includes(col));
            child.splice(i + 1, 0, {component: 'oh-grid-row', config: {}, slots: {default: [
              {component: 'oh-grid-col', config: {}, slots: {default: [
                {component: 'oh-webframe-card', config: {title: 'Shared forecast', src: summaryUrl, height: 390, borders: false}},
              ]}},
            ]}});
            changed++; i++;
          }
        }
        visit(row);
      }
    }
  }
  visit(component);
  if (changed !== 1) throw Error('Exactly one legacy forecast row required');
  const text = JSON.stringify(component);
  if ([...LEGACY, 'Forecast_PV_Error_7d', 'Forecast_Trough_Error_7d'].some(item => text.includes(item))) throw Error('Unmigrated legacy forecast reference remains');
  return {component, replacedForecasts: LEGACY, sharedFrames: 1};
}

export const SOLAR_RUNTIME_WRAPPER = '/static/household-shared-solar-runtime.html';
const runtimeCards = [
  { title: 'Runtime to Empty history', hash: 'fbaa4cec1a7eee88bd4429048cd7ce43af7a2968562ad98748eeac327034c7bb' },
  { title: 'Time to Full history', hash: '71e49b8859acf51c949daa23a5b4caf25dfa4e703d47d208ffc2002e41d5d0f9' },
];

export function migrateSolarRuntimePresentation(original) {
  if (original?.uid !== 'page_a7cb064d99' || Buffer.byteLength(JSON.stringify(original)) > 65536) {
    throw Error('Identified bounded Solar page required');
  }
  const component = structuredClone(original);
  const battery = component.slots?.default?.[0];
  const rows = battery?.slots?.default;
  const row = rows?.[1];
  const columns = row?.slots?.default;
  if (battery?.component !== 'oh-block' || battery.config?.title !== 'Battery'
    || row?.component !== 'oh-grid-row' || columns?.length !== 3) {
    throw Error('Expected isolated Solar runtime row');
  }
  for (const [index, { title, hash }] of runtimeCards.entries()) {
    const column = columns[index], cards = column?.slots?.default, card = cards?.[0];
    if (column?.component !== 'oh-grid-col' || !isDeepStrictEqual(column.config, {})
      || cards?.length !== 1 || card?.component !== 'oh-label-card' || card.slots || !card.config) {
      throw Error('Expected isolated Solar runtime card');
    }
    const config = Object.entries(card.config).sort(([a], [b]) => a.localeCompare(b));
    if (createHash('sha256').update(JSON.stringify(config)).digest('hex') !== hash) {
      throw Error('Unrecognized Solar runtime card');
    }
    const { action, actionAnalyzerItems, icon, item } = card.config;
    card.config = { title, action, actionAnalyzerItems, icon, item, iconColor: 'gray', label: 'View recorded estimates' };
  }
  rows.splice(1, 0, { component: 'oh-grid-row', config: {}, slots: { default: [
    { component: 'oh-grid-col', config: {}, slots: { default: [
      { component: 'oh-webframe-card', config: { src: SOLAR_RUNTIME_WRAPPER, height: 112, borders: false } },
    ] } },
  ] } });
  return { component };
}
