import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'

const code = readFileSync(new URL('../openhab/file-config/automation/js/lorawan-health.js', import.meta.url), 'utf8')
const epoch = Date.parse('2026-12-04T10:00:15Z')
const last = '2026-12-04T10:00:00.418887+00:00'

function fixture({ at = epoch, retained = 'NULL', viewService = 'online' } = {}) {
  let clock = at, gateway, rule
  const updates = []
  const items = {
    Earthship_Sensor_Service: { state: viewService },
    Earthship_Sensor_View_JSON: { state: 'NULL' },
    LoRaWAN_Last_Statistics: { state: retained },
  }
  for (const name of ['Gateway_Status', 'Last_Statistics_Display', 'Statistics_Age_Display', 'Pipeline', 'Sensors']) {
    items['LoRaWAN_' + name] = { state: 'NULL' }
  }
  for (const [name, item] of Object.entries(items)) item.postUpdate = value => {
    updates.push([name, value]); item.state = value
  }
  const rules = { JSRule(definition) { rule = definition } }
  const triggers = Object.fromEntries(['ItemStateUpdateTrigger', 'ItemStateChangeTrigger', 'GenericCronTrigger']
    .map(name => [name, (...args) => [name, ...args]]))
  class Clock extends Date { static now() { return clock } }
  const classes = {
    'java.time.Instant': { ofEpochMilli: value => value },
    'java.time.ZoneId': { of(id) { assert.equal(id, 'America/Denver'); return id } },
    'java.time.format.DateTimeFormatter': { ofPattern(pattern) {
      assert.equal(pattern, 'uuuu-MM-dd HH:mm:ss')
      return { withZone(timeZone) {
        const formatter = new Intl.DateTimeFormat('en', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
          hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' })
        return { format(value) {
          const { year, month, day, hour, minute, second } = Object.fromEntries(formatter.formatToParts(value).map(part => [part.type, part.value]))
          return `${year}-${month}-${day} ${hour}:${minute}:${second}`
        } }
      } }
    } },
  }
  runInNewContext(code, { require: () => ({ items: { getItem: name => items[name] }, rules, triggers }),
    Java: { type: name => classes[name] }, Date: Clock })
  function view(lastStats, overrides = {}) {
    gateway = { gateway_id: '0016c001f13c1808', health: 'ONLINE', last_stats_received_at: lastStats }
    items.Earthship_Sensor_View_JSON.state = JSON.stringify({ environment: 'production', gateways: [gateway], sensors: [],
      generated_at: new Date(clock - 5000).toISOString(), expires_at: new Date(clock + 10000).toISOString(), ...overrides })
  }
  return { view, items, updates, rule, advance(value) { clock += value }, read: id => items['LoRaWAN_' + id].state }
}

test('the owner publishes exact Denver time and whole-second age and leaves repeated raw receipts alone', () => {
  const f = fixture()
  f.view(last)
  f.rule.execute()
  assert.equal(f.rule.id, 'lorawan_gateway_health')
  assert.equal(f.rule.triggers.at(-1)[1], '0/10 * * * * ?')
  assert.equal(f.read('Last_Statistics'), last)
  assert.equal(f.read('Last_Statistics_Display'), '2026-12-04 03:00:00')
  assert.equal(f.read('Statistics_Age_Display'), '14 s')
  f.advance(9000); f.rule.execute()
  assert.equal(f.read('Statistics_Age_Display'), '23 s')
  assert.equal(f.updates.filter(([item]) => item === 'LoRaWAN_Last_Statistics').length, 1)
})

test('expiry closes age at the original deadline while the last timestamp remains displayed', () => {
  const f = fixture({ retained: '2026-12-04T03:00:00.418887-0700' })
  f.view(last); f.rule.execute()
  f.advance(10000); f.rule.execute()
  assert.equal(f.read('Gateway_Status'), 'UNKNOWN')
  assert.equal(f.read('Last_Statistics_Display'), '2026-12-04 03:00:00')
  assert.equal(f.read('Statistics_Age_Display'), 'Unknown')
  assert(!f.updates.some(([item]) => item === 'LoRaWAN_Last_Statistics'))
  f.view(new Date(epoch).toISOString()); f.rule.execute()
  assert.equal(f.read('Gateway_Status'), 'ONLINE')
  assert.equal(f.read('Statistics_Age_Display'), '10 s')
})

test('unavailable, future and off-site reports cannot produce a qualified age', () => {
  for (const [stat, overrides, service] of [
    [null, {}, 'online'], ['2099-12-01T10:00:00Z', {}, 'online'], [last, { environment: 'development' }, 'online'],
    [last, {}, 'offline'], [last, { gateways: null }, 'online'],
  ]) {
    const f = fixture({ viewService: service })
    f.view(stat, overrides); f.rule.execute()
    assert.equal(f.read('Last_Statistics_Display'), 'Awaiting report')
    assert.equal(f.read('Statistics_Age_Display'), 'Unknown')
  }
})

test('Denver formatting follows daylight saving and retained offset-qualified values', () => {
  const f = fixture({ at: Date.parse('2026-06-01T12:04:00Z'), retained: '2026-06-01T12:01:02.123Z[UTC]' })
  f.rule.execute()
  assert.equal(f.read('Last_Statistics_Display'), '2026-06-01 06:01:02')
  assert.equal(f.read('Statistics_Age_Display'), 'Unknown')
})
