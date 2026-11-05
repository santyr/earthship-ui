// Retained-source integration review only. Never execute a captured rule.
import {parse} from 'acorn';

const TEMPLATE = String.raw`var mappings = [];
function finiteNumber(state) {
  var n = parseFloat(String(state));
  return Number.isFinite(n) ? n : null;
}
var updated = [];
for (var i = 0; i < mappings.length; i++) {
  var m = mappings[i];
  var rawState = items.getItem(m.raw).state;
  var n = finiteNumber(rawState);
  if (n === null) { continue; }
  var val = n / m.scale;
  var text;
  if (m.unit === 'W' || m.unit === 'Wh' || m.unit === 's') {
    text = Math.round(val) + ' ' + m.unit;
  } else {
    text = val.toFixed(3).replace(/0+$/, '').replace(/\.$/, '') + ' ' + m.unit;
  }
  var target = items.getItem(m.scaled);
  if (String(target.state) !== text) {
    target.postUpdate(text);
    updated.push(m.scaled + '=' + text);
  }
}
var statusText = updated.length ? ('updated ' + updated.length + ' native MPPT60 quantity items') : 'idle (no raw changes)';
var statusItem = items.getItem('MPPT60_Native_Expansion_Status');
if (String(statusItem.state) !== statusText) statusItem.postUpdate(statusText);`;

const DIMENSIONS = new Map([
  ['mV', {unit: 'V', scale: 1000, type: 'ElectricPotential'}],
  ['mA', {unit: 'A', scale: 1000, type: 'ElectricCurrent'}],
  ['W', {unit: 'W', scale: 1, type: 'Power'}],
  ['Wh', {unit: 'Wh', scale: 1, type: 'Energy'}],
  ['sec', {unit: 's', scale: 1, type: 'Time'}],
]);
const STATUS = 'MPPT60_Native_Expansion_Status';
const unsupported = () => {throw new TypeError('Unsupported native quantity source or Item contract');};

function structural(tree) {
  let nodes = 0;
  function visit(value) {
    if (!value || typeof value !== 'object') return value;
    if (Array.isArray(value)) return value.map(visit);
    if (typeof value.type === 'string' && ++nodes > 200000) unsupported();
    return Object.fromEntries(Object.entries(value)
      .filter(([key]) => !['start', 'end', 'loc', 'raw'].includes(key))
      .map(([key, child]) => [key, visit(child)]));
  }
  return JSON.stringify(visit(tree));
}
const EXPECTED = structural(parse(TEMPLATE, {ecmaVersion: 'latest', sourceType: 'script'}));

export function analyzeNativeQuantityBindings(source, {items = []} = {}) {
  if (typeof source !== 'string' || source.length > 524288 || !Array.isArray(items)
    || items.length > 4096) unsupported();
  const metadata = new Map();
  for (const item of items) {
    if (!item || typeof item.name !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]{0,255}$/.test(item.name)
      || typeof item.type !== 'string' || item.type.length > 128 || metadata.has(item.name)) unsupported();
    metadata.set(item.name, item.type);
  }
  let tree;
  try {tree = parse(source, {ecmaVersion: 'latest', sourceType: 'script', locations: true});}
  catch {unsupported();}
  const declaration = tree.body[0];
  if (declaration?.type !== 'VariableDeclaration' || declaration.kind !== 'var'
    || declaration.declarations.length !== 1 || declaration.declarations[0].id.name !== 'mappings') unsupported();
  const table = declaration.declarations[0].init;
  if (table?.type !== 'ArrayExpression' || !table.elements.length || table.elements.length > 64) unsupported();
  const rows = [], destinations = new Set();
  for (const [index, node] of table.elements.entries()) {
    if (node?.type !== 'ObjectExpression' || node.properties.length !== 4) unsupported();
    const fields = new Map();
    for (const p of node.properties) {
      const key = p.key?.type === 'Identifier' ? p.key.name : p.key?.value;
      if (p.type !== 'Property' || p.computed || p.method || p.kind !== 'init'
        || !['raw', 'scaled', 'scale', 'unit'].includes(key) || fields.has(key)
        || p.value.type !== 'Literal') unsupported();
      fields.set(key, p.value.value);
    }
    const row = Object.fromEntries(fields);
    if (typeof row.raw !== 'string' || row.raw.length > 256 || typeof row.scaled !== 'string'
      || row.scaled.length > 256 || typeof row.unit !== 'string' || !Number.isFinite(row.scale)) unsupported();
    const match = /^MPPT60_Native_([A-Za-z0-9_]+)_(mV|mA|W|Wh|sec)$/.exec(row.raw);
    const dimension = match && DIMENSIONS.get(match[2]);
    if (!dimension || row.scaled !== 'MPPT60_' + match[1] || destinations.has(row.scaled)
      || row.unit !== dimension.unit || row.scale !== dimension.scale
      || metadata.get(row.raw) !== 'Number' || metadata.get(row.scaled) !== 'Number:' + dimension.type) unsupported();
    destinations.add(row.scaled);
    rows.push({...row, index, sourceLine: node.loc.start.line,
      sourceType: metadata.get(row.raw), targetType: metadata.get(row.scaled)});
  }
  if (metadata.get(STATUS) !== 'String') unsupported();
  // Only literal table data may differ from the fixed reviewed algorithm.
  // No partial match can hide mutation, escape, dynamic evaluation or commands.
  table.elements = [];
  if (structural(tree) !== EXPECTED) unsupported();
  const calls = [], states = [];
  function walk(node) {
    if (!node || typeof node !== 'object') return;
    if (node.type === 'CallExpression' && node.callee.type === 'MemberExpression'
      && ['getItem', 'postUpdate'].includes(node.callee.property.name)) calls.push(node);
    if (node.type === 'MemberExpression' && node.property.name === 'state') states.push(node);
    for (const [key, value] of Object.entries(node)) {
      if (['loc', 'start', 'end'].includes(key)) continue;
      if (Array.isArray(value)) value.forEach(walk);
      else if (value && typeof value.type === 'string') walk(value);
    }
  }
  walk(tree);
  const lookups = calls.filter(x => x.callee.property.name === 'getItem');
  const posts = calls.filter(x => x.callee.property.name === 'postUpdate');
  if (lookups.length !== 3 || posts.length !== 2 || states.length !== 3) unsupported();
  const operations = [], flows = [];
  function operation(kind, item, line, binding) {
    operations.push({operation: kind, item, line, installed: true,
      resolution: 'exact_native_quantity_source', bindings: [binding]});
  }
  for (const row of rows) {
    const binding = {name: 'mappings', row: row.index, line: row.sourceLine,
      role: 'closed_native_quantity_mapping'};
    operation('lookup', row.raw, lookups[0].loc.start.line, binding);
    operation('state_read', row.raw, states[0].loc.start.line, binding);
    operation('lookup', row.scaled, lookups[1].loc.start.line, binding);
    operation('state_read', row.scaled, states[1].loc.start.line, binding);
    operation('postUpdate', row.scaled, posts[0].loc.start.line, binding);
    flows.push({sourceItem: row.raw, targetItem: row.scaled, sourceType: row.sourceType,
      targetType: row.targetType, scale: row.scale, unit: row.unit, sourceLine: row.sourceLine,
      arithmetic: 'raw / scale', format: ['W', 'Wh', 's'].includes(row.unit)
        ? 'rounded_integer' : 'three_decimal_places_trimmed',
      publication: 'finite_number_and_changed_value_only', binding});
  }
  const statusBinding = {name: 'statusItem', role: 'fixed_native_quantity_status'};
  operation('lookup', STATUS, lookups[2].loc.start.line, statusBinding);
  operation('state_read', STATUS, states[2].loc.start.line, statusBinding);
  operation('postUpdate', STATUS, posts[1].loc.start.line, statusBinding);
  return {schema: 'earthship-native-quantity-binding-evidence/v1', operations, flows, unresolved: [],
    targetCodeExecuted: false, executionEligibilityQualified: false,
    physicalConversionQualified: false, retirementAuthorized: false};
}
