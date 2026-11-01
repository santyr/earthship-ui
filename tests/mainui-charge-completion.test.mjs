import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { buildUnknownCompletionView } from '../scripts/mainui-charge-completion.mjs';

const expression = "=Number(items.BMS_TimeToFull_Smoothed.state) > 0 ? 'Estimated ' + items.BMS_TimeToFull_Smoothed.state : (((items.BMS_SOC.state && items.BMS_SOC.state !== 'NULL') && Number(items.BMS_SOC.state) >= 99) ? 'Full' : '—')";
function fixture(uid = 'page_a7cb064d99') {
  return { uid, config: {}, slots: { default: [{ component: 'oh-label-card', config: {
    title: 'Time to Full', item: 'BMS_TimeToFull_Smoothed', action: 'analyzer',
    actionAnalyzerItems: ['BMS_TimeToFull_Smoothed'], label: expression,
    iconColor: "=Number(items.BMS_SOC.state) >= 99 ? 'green' : 'gray'",
  } }] } };
}
function evaluate(source, soc, minutes) {
  return vm.runInNewContext(source.slice(1), { items: {
    BMS_SOC: { state: String(soc) }, BMS_TimeToFull_Smoothed: { state: String(minutes) },
  } }, { timeout: 50 });
}
test('zero/missing runtime never proves completion at any reported SoC', () => {
  const original = fixture(), before = structuredClone(original);
  const { component } = buildUnknownCompletionView(original);
  const config = component.slots.default[0].config;
  for (const soc of [0, 50, 99, 100, 'NULL']) for (const minutes of [0, -1, 'NULL', 'UNDEF']) {
    assert.equal(evaluate(config.label, soc, minutes), 'Completion unknown');
  }
  for (const minutes of [10, 120, 2880]) assert.equal(evaluate(config.label, 100, minutes), evaluate(expression, 100, minutes));
  assert.equal(config.iconColor, 'gray');
  assert.deepEqual(original, before);
  assert.equal(config.action, before.slots.default[0].config.action);
  assert.deepEqual(config.actionAnalyzerItems, before.slots.default[0].config.actionAnalyzerItems);
});
test('widget after/style uses the same unknown completion semantics', () => {
  const value = fixture('battery-metrics-vertical'), config = value.slots.default[0].config;
  config.after = config.label; delete config.label; delete config.iconColor;
  config.style = { '--f7-list-item-after-color': '=items.BMS_SOC.state', color: 'white' };
  const result = buildUnknownCompletionView(value).component.slots.default[0].config;
  assert.equal(evaluate(result.after, 100, 0), 'Completion unknown');
  assert.equal(result.style['--f7-list-item-after-color'], '#AAAAAA');
  assert.equal(result.style.color, 'white');
});
test('unexpected consumer, layout or repeat repair is refused', () => {
  assert.throws(() => buildUnknownCompletionView(fixture('other')));
  const repaired = buildUnknownCompletionView(fixture()).component;
  assert.throws(() => buildUnknownCompletionView(repaired));
  assert.throws(() => buildUnknownCompletionView({ uid: 'page_a7cb064d99' }));
});
