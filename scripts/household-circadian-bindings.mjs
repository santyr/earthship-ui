// Exact-source review of an existing owner, never a rule executor or device API.
import {createHash} from 'node:crypto';
import {parse} from 'acorn';
import {analyzeItemBindings} from './household-consumer-bindings.mjs';

const SOURCE = '443da6c416ed6f456d9b81b90c95fdb365177a0140765e0ecb62f48e75becd67';
const unsupported = () => {throw new TypeError('Unsupported circadian source or Item contract');};

export function reviewCircadianBindings(source, {items = []} = {}) {
  if (typeof source !== 'string' || source.length > 524288
    || createHash('sha256').update(source).digest('hex') !== SOURCE
    || !Array.isArray(items) || items.length > 4096) unsupported();
  const metadata = new Map();
  for (const item of items) {
    if (!item || typeof item.name !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]{0,255}$/.test(item.name)
      || typeof item.type !== 'string' || item.type.length > 128 || metadata.has(item.name)) unsupported();
    metadata.set(item.name, item.type);
  }
  // Source identity pins the entire reviewed call graph, not just this table.
  // Only the three literal BULBS records reach the b.switchItem/b.actualItem
  // paths: filter callbacks at 79/94 and the const loop at 105. publishActual
  // receives that same b at 134/154; no external object supplies its Item names.
  const tree = parse(source, {ecmaVersion: 'latest', sourceType: 'script',
    allowReturnOutsideFunction: true, locations: true});
  const table = tree.body.find(x => x.type === 'VariableDeclaration'
    && x.declarations[0]?.id.name === 'BULBS')?.declarations[0].init;
  if (table?.type !== 'ArrayExpression' || table.elements.length !== 3) unsupported();
  const bulbs = table.elements.map(row => ({...Object.fromEntries(row.properties.map(p =>
    [p.key.name, p.value.value])), line: row.loc.start.line}));
  const requireType = (name, type) => {if (metadata.get(name) !== type) unsupported();};
  for (const b of bulbs) {requireType(b.switchItem, 'Switch');requireType(b.actualItem, 'Number');}
  requireType('LivingRoomCircadian_Enable', 'Switch');
  requireType('Sun_Circadian_Temperature', 'Number:Temperature');
  requireType('LivingRoomCircadian_TargetK', 'Number');
  requireType('LivingRoomCircadian_LastResult', 'String');
  const ordinary = analyzeItemBindings(source, {itemNames: [...metadata.keys()]});
  const switchRows = bulbs.map(b => ({item: b.switchItem, bulb: b}));
  const postRows = [...bulbs.map(b => ({item: b.actualItem, bulb: b})),
    {item: 'LivingRoomCircadian_TargetK', callerLines: [74, 102]},
    {item: 'LivingRoomCircadian_LastResult', callerLines: [69, 75, 174]}];
  const operations = [...ordinary.operations];
  function add(operation, line, rows) {
    for (const row of rows) operations.push({operation, line, item: row.item, installed: true,
      resolution: 'exact_reviewed_circadian_source', bindings: [{
        role: row.bulb ? 'reviewed_literal_bulb_record' : 'reviewed_literal_post_caller',
        reviewedSourceSha256: SOURCE,
        ...(row.bulb ? {recordLine: row.bulb.line, bulbUID: row.bulb.uid,
          ...(row.item === row.bulb.actualItem ? {callerLines: [65, 109, 116, 122, 137, 166],
            publishActualCallerLines: [134, 154]} : {loopLine: 105, filterLine: 79})}
          : {callerLines: row.callerLines})}]});
  }
  for (const unresolved of ordinary.unresolved) {
    const operation = unresolved.operation.replace(/^dynamic_/, '');
    if (unresolved.line === 22 && operation === 'lookup'
      || unresolved.line === 23 && operation === 'postUpdate') add(operation, unresolved.line, postRows);
    else if ([80, 107, 132, 136].includes(unresolved.line)
      && ['lookup', 'state_read'].includes(operation)) add(operation, unresolved.line, switchRows);
    else unsupported(); // Never silently discard another unresolved operation.
  }
  // The generic analyzer cannot type item.state here until the post helper's
  // complete target set is known. Retain that additional potential read too.
  add('state_read', 23, postRows);
  return {...ordinary, schema: 'earthship-reviewed-circadian-bindings/v1', sourceSha256: SOURCE,
    operations, unresolved: [], bulbs,
    reviewScope: 'exact source potential Item targets and raw device request identities',
    deviceActions: {service: 'smartlife.iot.smartbulb.lightingservice',
      targetThingUIDs: bulbs.map(b => b.uid), methods: ['get_light_state', 'transition_light_state'],
      actionLookupLine: 129, dispatchLine: 51, transitionLine: 152,
      transitionFields: ['ignore_default', 'color_temp', 'transition_period'], executed: false},
    intrinsicRuntimeQualified: false, physicalActionQualified: false,
    targetCodeExecuted: false, executionEligibilityQualified: false, retirementAuthorized: false};
}
