import test from 'node:test';
import assert from 'node:assert/strict';

const mapping = (stem = 'Voltage', suffix = 'mV', scale = 1000, unit = 'V') =>
  ({raw: `MPPT60_Native_${stem}_${suffix}`, scaled: `MPPT60_${stem}`, scale, unit});
const types = {V: 'ElectricPotential', A: 'ElectricCurrent', W: 'Power', Wh: 'Energy', s: 'Time'};
function metadata(rows) {
  return [...rows.flatMap(row => [{name: row.raw, type: 'Number'},
    {name: row.scaled, type: 'Number:' + types[row.unit]}]),
  {name: 'MPPT60_Native_Expansion_Status', type: 'String'}];
}
function source(rows = [mapping()]) {
  return `var mappings = ${JSON.stringify(rows)};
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
    text = val.toFixed(3).replace(/0+$/, '').replace(/\\.$/, '') + ' ' + m.unit;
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
}
const review = async (text, items) => (await import('./household-native-quantity-bindings.mjs'))
  .analyzeNativeQuantityBindings(text, {items});

test('closed native conversion exposes reads, writes, units and literal scale', async () => {
  const rows = [mapping(), mapping('ActiveToday', 'sec', 1, 's')];
  const r = await review(source(rows), metadata(rows));
  assert.equal(r.schema, 'earthship-native-quantity-binding-evidence/v1');
  assert.equal(r.flows.length, 2);
  assert.deepEqual(r.flows.map(x => [x.sourceItem, x.targetItem, x.scale, x.unit]),
    rows.map(x => [x.raw, x.scaled, x.scale, x.unit]));
  assert.equal(r.flows[1].targetType, 'Number:Time');
  assert.equal(r.operations.filter(x => x.operation === 'postUpdate').length, 3);
  assert.equal(r.operations.filter(x => x.operation === 'state_read').length, 5);
  assert(r.operations.every(x => x.installed && Number.isInteger(x.line)));
  assert.equal(r.targetCodeExecuted, false);
  assert.equal(r.executionEligibilityQualified, false);
});

test('all supported dimensions preserve literal native scaling', async () => {
  const rows = [mapping(), mapping('Current', 'mA', 1000, 'A'), mapping('Power', 'W', 1, 'W'),
    mapping('Energy', 'Wh', 1, 'Wh'), mapping('ActiveToday', 'sec', 1, 's')];
  const r = await review(source(rows), metadata(rows));
  assert.deepEqual(r.flows.map(x => x.unit), ['V', 'A', 'W', 'Wh', 's']);
  assert.deepEqual(r.flows.map(x => x.format), ['three_decimal_places_trimmed', 'three_decimal_places_trimmed',
    'rounded_integer', 'rounded_integer', 'rounded_integer']);
});

test('comments, whitespace and quote spelling preserve structural review', async () => {
  const rows = [mapping()];
  const r = await review('// retained copy\n' + source(rows).replaceAll('var ', 'var  ')
    .replace("'idle (no raw changes)'", '"idle (no raw changes)"'), metadata(rows));
  assert.equal(r.flows[0].sourceLine, 2);
  assert.equal(r.flows[0].sourceItem, rows[0].raw);
});

for (const [name, change] of [
  ['extra side effect', s => s + "\nitems.getItem('Feeder').sendCommand('ON');"],
  ['changed finite check', s => s.replace('Number.isFinite(n)', 'true')],
  ['changed arithmetic', s => s.replace('n / m.scale', 'n * m.scale')],
  ['changed rounding', s => s.replace('Math.round(val)', 'Math.ceil(val)')],
  ['removed de-churn', s => s.replace('String(target.state) !== text', 'true')],
  ['changed target', s => s.replace('items.getItem(m.scaled)', 'items.getItem(event.itemName)')],
  ['mapping mutation', s => s.replace('var updated = [];', "var updated = []; mappings[0].scaled='Feeder';")],
  ['mapping escape', s => s.replace('var updated = [];', 'var updated = []; register(mappings);')],
  ['loop bound', s => s.replace('i < mappings.length', 'i < event.limit')],
  ['changed status target', s => s.replace('MPPT60_Native_Expansion_Status', 'Other_Status')],
]) test(name + ' cannot qualify the fixed native algorithm', async () => {
  const rows = [mapping()];
  await assert.rejects(review(change(source(rows)), metadata(rows)), /native quantity/);
});

test('dynamic mappings and accessor/spread records refuse', async () => {
  for (const expression of ['event.rows', '[...other]', '[{get raw(){return "A";}}]',
    '[{...other, raw:"A"}]']) {
    await assert.rejects(review(source().replace(JSON.stringify([mapping()]), expression), metadata([mapping()])), /native quantity/);
  }
});

test('duplicate destinations, cross-wiring and unsupported scale/unit refuse', async () => {
  for (const rows of [[mapping(), mapping()], [mapping('Voltage', 'mV', 1, 'V')],
    [{...mapping(), scaled: 'MPPT60_Other'}], [mapping('ActiveToday', 'sec', 1, 'h')],
    [mapping('Voltage', 'mV', 1000, 'A')], [{...mapping(), raw: 'Feeder'}]]) {
    await assert.rejects(review(source(rows), metadata(rows)), /native quantity/);
  }
});

test('missing, duplicate and wrong declared Item types refuse', async () => {
  const rows = [mapping()], items = metadata(rows);
  for (const changed of [items.slice(1), [...items, items[0]],
    items.map(x => x.name === rows[0].scaled ? {...x, type: 'Number:Power'} : x),
    items.map(x => x.name === rows[0].raw ? {...x, type: 'Number:ElectricPotential'} : x),
    items.map(x => x.type === 'String' ? {...x, type: 'Switch'} : x)]) {
    await assert.rejects(review(source(rows), changed), /native quantity/);
  }
});

test('closed mapping bounds and invocation isolation are explicit', async () => {
  const rows = Array.from({length: 64}, (_, i) => mapping('Value' + i));
  assert.equal((await review(source(rows), metadata(rows))).flows.length, 64);
  await assert.rejects(review(source([...rows, mapping('Overflow')]), metadata(rows)), /native quantity/);
  await assert.rejects(review(source([]), metadata([])), /native quantity/);
  const single = await review(source(), metadata([mapping()]));
  assert.equal(single.flows.length, 1);
  assert(!single.flows.some(x => x.sourceItem.includes('Value')));
});

test('source and metadata bounds refuse before attempting a structural match', async () => {
  await assert.rejects(review(' '.repeat(524289), metadata([mapping()])), /native quantity/);
  await assert.rejects(review(source(), Array(4097).fill({name: 'A', type: 'Number'})), /native quantity/);
  await assert.rejects(review(source(), null), /native quantity/);
  await assert.rejects(review('('.repeat(20000), metadata([mapping()])), /native quantity/);
});

test('opaque evaluation is refused without executing any target code', async () => {
  const name = '__nativeQuantityReviewExecuted';
  assert.equal(globalThis[name], undefined);
  await assert.rejects(review(source() + `\nglobalThis.${name}=true;`, metadata([mapping()])), /native quantity/);
  assert.equal(globalThis[name], undefined);
});
