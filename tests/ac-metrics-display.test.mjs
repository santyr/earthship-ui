import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'
import { migrateAcMetricsDisplay } from '../scripts/mainui-ac-metrics-display.mjs'

const code = readFileSync(new URL('../openhab/file-config/automation/js/ac-metrics-presentation.js', import.meta.url), 'utf8')
const at = Date.parse('2026-12-04T10:00:00Z')
const power = 'ConextGateway_ACPowerValue', current = 'ConextGateway_ACTotalCurrentValue'
const reading = (state, timestamp, format) => ({
  state,
  lastStateUpdateInstant: timestamp === null ? null : { toEpochMilli: () => timestamp },
  rawState: format && { format },
})

function fixture() {
  let now = at, rule
  const updates = []
  const display = { state: 'NULL', postUpdate(value) { updates.push(value); display.state = value } }
  const source = {
    [power]: reading('92.1 W', at - 2000, pattern => { assert.equal(pattern, '%d %unit%'); return '92 W' }),
    [current]: reading('0.891 A', at - 1000, pattern => { assert.equal(pattern, '%.2f %unit%'); return '0.89 A' }),
    AC_Metrics_Display: display,
  }
  class Clock extends Date { static now() { return now } }
  runInNewContext(code, { Date: Clock, require() {
    return { items: { getItem: name => source[name] }, rules: { JSRule(value) { rule = value } },
      triggers: { ItemStateUpdateTrigger: name => name, GenericCronTrigger: expression => expression } }
  } })
  return { source, display, updates, run: () => rule.execute(), advance: value => { now += value }, triggers: rule.triggers }
}

test('native source clocks and formatting survive the move to the display rule', () => {
  const f = fixture()
  f.run(); f.run()
  assert.deepEqual(f.updates, ['92 W | 0.89 A'])
  assert.deepEqual(Array.from(f.triggers), [power, current, '0/5 * * * * ?'])
  f.advance(28000); f.run()
  assert.equal(f.display.state, '— | 0.89 A')
  f.advance(1000); f.run()
  assert.equal(f.display.state, '— | —')
})

test('actual zero is visible but invalid units, undefined values and future clocks do not render', () => {
  const f = fixture()
  f.source[power] = reading('0 W', at, () => '0 W')
  f.source[current] = reading('UNDEF', at, () => assert.fail('invalid value formatted'))
  f.run()
  assert.equal(f.display.state, '0 W | —')
  f.source[power] = reading('98 V', at, () => assert.fail('wrong unit formatted'))
  f.source[current] = reading('2 A', at + 1, () => assert.fail('future clock formatted'))
  f.run()
  assert.equal(f.display.state, '— | —')
})

test('the exact widget transformation keeps its analyzer, style and other fields', () => {
  const label = "=(items.ConextGateway_ACPowerValue.displayState || items.ConextGateway_ACPowerValue.state) + ' | ' + (items.ConextGateway_ACTotalCurrentValue.displayState || items.ConextGateway_ACTotalCurrentValue.state)"
  const original = { uid: 'ac-metrics-combined', component: 'oh-label-card', config: {
    label, action: 'analyzer', actionAnalyzerItems: [power, current], style: { color: 'currentColor' },
  } }
  const { component } = migrateAcMetricsDisplay(original)
  assert.deepEqual(component, { ...original, config: { ...original.config, label: '=items.AC_Metrics_Display.state' } })
  assert.equal(original.config.label, label)
  assert.throws(() => migrateAcMetricsDisplay({ ...original, config: { ...original.config, actionAnalyzerItems: [current] } }), /Unrecognized AC metrics widget/)
})
