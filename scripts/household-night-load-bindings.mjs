// Exact-source target inventory only; never execute or enable this controller.
import {createHash} from 'node:crypto';
import {parse} from 'acorn';
import {analyzeItemBindings} from './household-consumer-bindings.mjs';

const SOURCE = 'fb41b43161fb6a69e55199d02d15c9f2645d76ddd61d4b327f8a06c3f366373e';
const unsupported = () => {throw new TypeError('Unsupported night-load source or Item contract');};

export function reviewNightLoadBindings(source, {items = []} = {}) {
  if (typeof source !== 'string' || source.length > 524288
    || createHash('sha256').update(source).digest('hex') !== SOURCE
    || !Array.isArray(items) || items.length > 4096) unsupported();
  const metadata = new Map();
  for (const item of items) {
    if (!item || typeof item.name !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]{0,255}$/.test(item.name)
      || typeof item.type !== 'string' || item.type.length > 128 || metadata.has(item.name)) unsupported();
    metadata.set(item.name, item.type);
  }
  const tree = parse(source, {ecmaVersion: 'latest', sourceType: 'script', locations: true});
  const declaration = name => tree.body.flatMap(x => x.type === 'VariableDeclaration' ? x.declarations : [])
    .find(x => x.id.name === name)?.init;
  const deviceTargets = declaration('DEVICE_ITEMS').properties.map(p => ({
    device: p.key.name ?? p.key.value, item: p.value.value, sourceLine: p.loc.start.line}));
  const matrices = Object.fromEntries(['ON','OFF'].map(name => [name,
    declaration(name + '_MATRIX').elements.map(row => ({item: row.elements[0].value,
      command: row.elements[1].value, sourceLine: row.loc.start.line}))]));
  const allowedCommands = declaration('COMMANDS').arguments[0].elements.map(x => x.value);
  const stateRows = [...deviceTargets.map(row => ({...row,
    callerLines: row.device === 'dishwasher' ? [542,729,820]
      : row.device === 'shureflo' ? [542,563,729,820] : [729,820]})),
    {item: 'OverrideSwitch', callerLines: [811]}, {item: 'FeederOverride', callerLines: [732]}];
  // The exact source pins the own-key guard (279), fresh primitive-only request
  // copy (285-291), and sole handleDevice assignment (761). DEVICE_ITEMS has no
  // writes/escapes; scheduleDeviceVerify receives the same parsed request at 857.
  // Its provider alias (706) and the callbacks only read the copied device key.
  // Matrix rows are used only by the literal loops and the read-only some probe.
  for (const row of stateRows) if (metadata.get(row.item) !== 'Switch') unsupported();
  for (const name of ['NightLoadOverride_Request','NightLoadOverride_Result',
    'NightLoadDevice_Request','NightLoadDevice_Result']) if (metadata.get(name) !== 'String') unsupported();
  const ordinary = analyzeItemBindings(source, {itemNames: [...metadata.keys()]});
  if (ordinary.operations.some(x => !x.installed)) unsupported();
  const operations = [...ordinary.operations];
  for (const unresolved of ordinary.unresolved) {
    const operation = unresolved.operation.replace(/^dynamic_/, ''), line = unresolved.line;
    let rows, role;
    if (line === 194 && ['lookup','state_read'].includes(operation)) {
      rows = stateRows; role = 'reviewed_state_helper_domain';
    } else if ([592,596].includes(line) && ['lookup','sendCommand'].includes(operation)) {
      rows = matrices[line === 592 ? 'ON' : 'OFF']; role = 'reviewed_literal_command_matrix';
    } else if (line === 856 && ['lookup','sendCommand'].includes(operation)) {
      rows = deviceTargets; role = 'reviewed_validated_device_key';
    } else unsupported(); // Never silently discard another unresolved site.
    for (const row of rows) operations.push({operation, line, item: row.item, installed: true,
      resolution: 'exact_reviewed_night_load_source', bindings: [{role, reviewedSourceSha256: SOURCE,
        ...(row.sourceLine ? {sourceLine: row.sourceLine} : {}),
        ...(row.callerLines ? {callerLines: row.callerLines} : {}),
        ...(row.device ? {device: row.device, ownKeyGuardLine: 279, providerAliasLine: 706} : {}),
        ...(operation === 'sendCommand' ? {potentialCommands: row.command ? [row.command] : allowedCommands} : {})}]});
  }
  return {...ordinary, schema: 'earthship-reviewed-night-load-bindings/v1', sourceSha256: SOURCE,
    operations, unresolved: [], matrices,
    deviceSelection: {targets: deviceTargets, allowedCommands, ownKeyGuardLine: 279,
      parsedRequestLine: 761, providerAliasLine: 706, dispatchLine: 856, verifyCallLine: 857},
    reviewScope: 'potential Item target domains in exact source; controller behavior unchanged',
    targetCodeExecuted: false, commandsSent: false, intrinsicRuntimeQualified: false,
    executionEligibilityQualified: false, physicalActionQualified: false, retirementAuthorized: false};
}
