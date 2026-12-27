import test from 'node:test'
import assert from 'node:assert/strict'
import { parse } from 'acorn'
import { readdirSync, readFileSync } from 'node:fs'
import { dirname, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

import { createHistoryReader } from '../src/server/presentation/historyReader.js'
import { createOpenhabItemReader } from '../src/server/presentation/itemReader.js'

const root = fileURLToPath(new URL('../', import.meta.url))
// Only the projection graph. The application composition root also wires
// separately authorized operator interactions and the openHAB transport.
const roots = [
  'src/lib/household/observationServer.js', 'src/lib/household/adviceServer.js',
  ...readdirSync(resolve(root, 'src/server/presentation'), { recursive: true })
    .filter(name => name.endsWith('.js') && !['plugin.js', 'historyReader.js', 'itemReader.js'].includes(name))
    .map(name => 'src/server/presentation/' + name),
]
const dependencies = new Set(['node:crypto', 'node:fs', 'node:fs/promises', 'node:os', 'node:path', 'suncalc'])
const forbidden = new Set(['fetch', 'fetchImpl', 'WebSocket', 'XMLHttpRequest', 'EventSource', 'Worker',
  'require', 'execFile', 'spawn', 'sendCommand', 'postUpdate', 'runInference', 'fitModel'])

function inspect(entries, read) {
  const pending = [...entries], visited = new Set()
  while (pending.length) {
    const path = pending.pop()
    if (visited.has(path)) continue
    visited.add(path)
    function visit(node) {
      if (!node || typeof node !== 'object') return
      if (node.type === 'ImportExpression') throw Error(path + ': dynamic import')
      if (node.type === 'Identifier' && forbidden.has(node.name)) throw Error(path + ': ' + node.name)
      if (node.type === 'MemberExpression' && forbidden.has(node.property.value)) throw Error(path + ': ' + node.property.value)
      if (node.source && ['ImportDeclaration', 'ExportNamedDeclaration', 'ExportAllDeclaration'].includes(node.type)) {
        const name = node.source.value
        if (name.startsWith('.')) {
          const next = relative(root, resolve(root, dirname(path), name))
          if (!next.startsWith('src/')) throw Error(path + ': outside projection sources ' + name)
          // The history adapter also exports a pure retry delay. No projection
          // may import the client factory or a namespace containing it.
          if (next === 'src/server/presentation/historyReader.js') {
            const [spec] = node.specifiers ?? []
            if (node.type !== 'ImportDeclaration' || node.specifiers.length !== 1 ||
                spec.type !== 'ImportSpecifier' || spec.imported.name !== 'historyRetryDelay') {
              throw Error(path + ': history transport')
            }
          } else pending.push(next)
        } else if (!dependencies.has(name)) throw Error(path + ': ' + name)
      }
      for (const child of Object.values(node)) visit(child)
    }
    visit(parse(read(path), { ecmaVersion: 'latest', sourceType: 'module' }))
  }
  return visited
}


test('presentation modules cannot directly acquire provider data, execute models or issue commands', () => {
  const files = inspect(roots, path => readFileSync(resolve(root, path), 'utf8'))
  for (const name of ['server/presentation/legacyDailyForecast', 'server/presentation/forecastProducer',
    'server/presentation/sharedWeatherScopes', 'lib/household/state', 'lib/energy/selectedDailyPv', 'server/presentation/forecastLineage']) {
    assert.ok(files.has('src/' + name + '.js'))
  }
})

test('follow imports and re-exports through cycles and reject provider or command paths', () => {
  for (const [code, reason] of [
    ["import { get } from 'node:https'", /node:https/],
    ["export * from 'node:child_process'", /node:child_process/],
    ["import * as history from './server/presentation/historyReader.js'", /history transport/],
    ["export * from './server/presentation/historyReader.js'", /history transport/],
    ["import('./model.js')", /dynamic import/],
    ["const acquire = globalThis['fetch']", /fetch/],
    ['const acquire = fetch', /fetch/],
    ["item.sendCommand('ON')", /sendCommand/],
    ['kernel.runInference()', /runInference/],
    ['trainer.fitModel()', /fitModel/],
  ]) {
    const modules = { 'src/root.js': "export * from './a.js'", 'src/a.js': "import './root.js'; " + code }
    assert.throws(() => inspect(['src/root.js'], name => modules[name]), reason)
  }
})

test('presentation adapters read only registered openHAB Items and their history', async () => {
  const name = 'Outdoor_Temperature'
  const upstream = 'http://openhab.invalid'
  const requests = []
  const options = {
    upstream, items: [name], now: () => Date.parse('2026-01-02T00:00:00Z'),
    fetchImpl: async (input, init) => {
      const url = new URL(input)
      assert.equal(url.origin, upstream)
      assert.equal(init.method ?? 'GET', 'GET')
      assert.equal(init.body, undefined)
      assert.equal(init.redirect, 'error')
      requests.push(url.pathname)
      return Response.json(url.pathname.startsWith('/rest/persistence/') ? { data: [] } : { name, state: '42' })
    },
  }
  const item = createOpenhabItemReader(options)
  const history = createHistoryReader(options)
  const window = { starttime: '2026-01-01T00:00:00Z', endtime: '2026-01-01T01:00:00Z' }
  try {
    assert.equal((await item.read(name)).state, '42')
    assert.deepEqual((await history.read(name, window)).rows, [])
    await assert.rejects(item.read('Unknown'))
    await assert.rejects(history.read('Unknown', window))
    assert.deepEqual(requests, ['/rest/items/' + name, '/rest/persistence/items/' + name])
  } finally {
    item.close()
    history.close()
  }
})
