import test from 'node:test';
import assert from 'node:assert/strict';
import { associateRuleSources as match } from './household-rule-sources.mjs';

const rule = (source, uid = 'one') => ({ uid, configuration: { type: 'application/javascript', source } });
const file = (source, path = '/captured/a.js') => ({ path, source });
test('matches exact callback span, preserving its containing source identity', () => {
  const r = match([rule('() => value')], [file('const value = 1; register(() => value);')]);
  assert.equal(r.associations[0].classification, 'one_exact_function_span');
  assert.equal(r.associations[0].matches[0].start_utf16, 26);
  assert.equal(r.registered_callback_execution_proven, false);
  assert.equal(r.source_module_closures_proven, false);
  assert.equal(r.retirement_eligible, false);
});
test('retains duplicate spans in the same file and across files', () => {
  const r = match([rule('() => 1')], [file('a(() => 1); b(() => 1);'), file('a(() => 1);', '/captured/b.js')]);
  assert.equal(r.associations[0].classification, 'ambiguous_exact_function_spans');
  assert.equal(r.associations[0].matches.length, 3);
});
test('does not treat comments or string literals as functions', () => {
  assert.equal(match([rule('() => 1')], [file('// () => 1\nconst s = "() => 1";')])
    .associations[0].matches.length, 0);
});
test('does not normalize whitespace or infer callback identity from UID', () => {
  assert.equal(match([rule('() => 1', 'a')], [file('a(()=>1);')]).associations[0].classification,
    'no_exact_function_span');
});
test('target source is parsed without executing top-level statements or callbacks', () => {
  delete globalThis.ruleSourceExecuted;
  match([rule('() => { globalThis.ruleSourceExecuted = true; }')],
    [file('globalThis.ruleSourceExecuted = true; a(() => { globalThis.ruleSourceExecuted = true; });')]);
  assert.equal(globalThis.ruleSourceExecuted, undefined);
});
test('supports declarations and reports UTF16 offsets', () => {
  const s = 'function run() { return 1; }';
  const r = match([rule(s)], [file(`const emoji = "🌎"; ${s}`)]);
  assert.equal(r.associations[0].matches[0].start_utf16, 20);
});
test('parse failure leaves incomplete source inventory explicit', () => {
  const r = match([rule('() => 1')], [file('a(')]);
  assert.equal(r.source_inventory_complete, false);
  assert.equal(r.files[0].parsed, false);
});
test('extracts a sole registered function beneath metadata comments without rewriting it', () => {
  const r = match([rule('// reported header\n() => 1')], [file('a(() => 1);')]);
  assert.equal(r.associations[0].classification, 'one_exact_function_span');
  assert.equal(r.associations[0].registered_span.start_utf16, 19);
  assert.notEqual(r.associations[0].registered_span.sha256, r.associations[0].source_sha256);
});
test('refuses extra registered statements and malformed or nonfunction metadata', () => {
  for (const source of ['a(); () => 1', '(', '42', '() => 1; ;']) {
    assert.equal(match([rule(source)], [file('a(() => 1);')]).associations[0].classification,
      'no_single_registered_function');
  }
});
test('missing and other-language configuration sources remain unsupported', () => {
  const r = match([{ uid: 'a' }, { uid: 'b', configuration: { type: 'text/python', source: '() => 1' } }], []);
  assert.ok(r.associations.every(x => x.classification === 'source_unavailable_or_unsupported'));
});
test('rejects duplicate identities and oversized or malformed inputs', () => {
  assert.throws(() => match([rule('a'), rule('b')], []));
  assert.throws(() => match([], [file('a'), file('b')]));
  assert.throws(() => match([rule('a'.repeat(524289))], []));
  assert.throws(() => match([], [file(null)]));
  assert.throws(() => match(new Array(4097), []));
});
