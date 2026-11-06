// Static target inventory only. Never load or execute the inspected rule.
import {createHash} from 'node:crypto';
import {analyzeItemBindings} from './household-consumer-bindings.mjs';

const sources = new Map([
  ['hex_schneider_safety', ['schneider', 'e905a6fdcdba22bef61e9b429390b982ead2aab31f2d5a8bfa971f83566fb3ec']],
  ['lightning_goats_held_canary_bootstrap', ['LightningGoatsHeldCanary', '797d9f11d39597834d507b4d37eb6fe61feb0a6e4d31d07aa72a998158d36b27']],
  ['lightning_goats_held_canary2_bootstrap', ['LightningGoatsHeldCanary2', '6770897710ff74df5f05be89f259732bdcd9c36aea6bf3d299a2787495a2feb1']],
  ['/etc/openhab/automation/js/battery-icon.js', ['battery', 'bc6c0954b232902d4b5af444b6381cf5c8ea4af062aa5a12b8195de364729b45']],
]);
const unsupported = () => {throw new TypeError('Unsupported observation source identity or Item contract');};
const timestamps = ['Schneider_DCData_LastUpdate', 'Schneider_MPPT60_Fast_LastUpdate',
  'Schneider_ChargerStatus_LastUpdate', 'Schneider_ACLoad_LastUpdate'];
const eventTables = [
  ['DCData_Native_Voltage_Raw_cV', 'DCData_Native_Current_Raw_cA', 'DCData_Native_Power_Raw_W'],
  ['MPPT60_Native_PV_Voltage_mV', 'MPPT60_Native_PV_Current_mA', 'MPPT60_Native_PV_Power_W', 'MPPT60_PV_Power'],
  ['MPPT60_Native_ChargerStatusCode', 'ChargerStatus'], ['ConextGateway_ACPowerValue'],
];

export function reviewObservationBindings(source, {sourceId, items = []} = {}) {
  const spec = sources.get(sourceId);
  if (!spec || typeof source !== 'string' || source.length > 524288
    || createHash('sha256').update(source).digest('hex') !== spec[1]
    || !Array.isArray(items) || items.length > 4096) unsupported();
  const metadata = new Map();
  for (const item of items) {
    if (!item || typeof item.name !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]{0,255}$/.test(item.name)
      || typeof item.type !== 'string' || item.type.length > 128 || metadata.has(item.name)) unsupported();
    metadata.set(item.name, item.type);
  }
  const [variant, sourceSha256] = spec;
  let targets, eventInputs = [], persistenceReferences = [], stateTargets = [];
  if (variant === 'schneider') {
    const powers = ['MPPT60_PV_Power', 'ConextGateway_ACPowerValue'];
    const strings = ['ChargerStatus', 'SchneiderChargeState', 'SchneiderTelemetry_Status'];
    const numbers = eventTables.flat().filter(x => !powers.includes(x) && !strings.includes(x));
    targets = [...numbers.map(item => ({item, type: 'Number'})),
      ...powers.map(item => ({item, type: 'Number:Power'})),
      ...strings.map(item => ({item, type: 'String'})),
      ...timestamps.map(item => ({item, type: 'DateTime'}))];
    stateTargets = ['DCData_Native_Voltage_Raw_cV', 'DCData_Native_Current_Raw_cA',
      'MPPT60_Native_PV_Power_W', ...powers, 'MPPT60_Native_ChargerStatusCode', ...strings, ...timestamps];
    eventInputs = eventTables.map((table, i) => ({items: [...table], timestampItem: timestamps[i]}));
  } else if (variant === 'battery') {
    targets = [{item: 'BMS_SOC', type: 'Number'}, {item: 'DCData_Current', type: 'Number:ElectricCurrent'},
      {item: 'BatteryIcon', type: 'String'}, {item: 'BatteryChargingStatus', type: 'Switch'}];
  } else {
    targets = [['Count', 'Number'], ['Journal', 'String'], ['Fault', 'Switch']]
      .map(([suffix, type]) => ({item: variant + suffix, type}));
    persistenceReferences = targets.map(({item}) => ({item, service: 'jdbc', line: 1,
      resolution: 'exact_reviewed_literal_canary_loop', executed: false}));
  }
  for (const {item, type} of targets) if (metadata.get(item) !== type) unsupported();
  const ordinary = analyzeItemBindings(source, {itemNames: [...metadata.keys()]});
  if (ordinary.operations.some(x => !x.installed)) unsupported();
  const operations = [...ordinary.operations];
  const add = (operation, line, item) => operations.push({operation, line, item, installed: true,
    resolution: 'exact_reviewed_observation_source',
    bindings: [{role: 'reviewed_fixed_observation_target', sourceId, reviewedSourceSha256: sourceSha256}]});
  for (const site of ordinary.unresolved) {
    const operation = site.operation.replace(/^dynamic_/, '');
    if (variant === 'schneider' && site.line === 40 && ['lookup', 'state_read'].includes(operation)) {
      for (const item of stateTargets) add(operation, site.line, item);
    } else if (variant === 'battery' && [92, 142].includes(site.line) && operation === 'postUpdate') {
      add(operation, site.line, 'BatteryIcon');
    } else if (!['schneider', 'battery'].includes(variant) && site.line === 1 && operation === 'lookup') {
      for (const {item} of targets) add(operation, 1, item);
    } else unsupported();
  }
  // Two var declarations have the same literal target in this exact source.
  // The generic analyzer conservatively omitted their member state reads.
  if (variant === 'battery') for (const line of [90, 140]) {
    if (!operations.some(x => x.operation === 'state_read' && x.line === line && x.item === 'BatteryIcon'))
      add('state_read', line, 'BatteryIcon');
  }
  return {...ordinary, schema: 'earthship-reviewed-observation-bindings/v1', sourceId,
    sourceSha256, variant, targets, operations, unresolved: [], eventInputs, persistenceReferences,
    ...(variant === 'battery' ? {registrationLiteralId: 'UpdateBatteryIcon', loadedRegistrationQualified: false} : {}),
    reviewScope: 'potential target identities in four exact source definitions',
    targetCodeExecuted: false, commandsSent: false, itemUpdatesSent: false, persistenceExecuted: false,
    intrinsicRuntimeQualified: false, executionEligibilityQualified: false, retirementAuthorized: false};
}
