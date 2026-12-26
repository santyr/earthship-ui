import test from 'node:test'
import assert from 'node:assert/strict'
import { parse } from 'acorn'
import { readFileSync } from 'node:fs'
import { dirname, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

// Only the projection graph. The application composition root also wires
// separately authorized operator interactions and the openHAB transport.
const roots = [
  'src/lib/household/observationServer.js', 'src/lib/household/adviceServer.js',
  ...['forecastProducer', 'forecastInputsReader', 'sharedStateReader', 'weatherSupplementReader',
    'forecastDetails', 'sharedWeatherScopes', 'sharedForecastPanels', 'householdAdvice',
    'energyForecast', 'energyAnalytics', 'storageForecast', 'thermalModel', 'lastWeatherForecast']
    .map(name => 'src/server/presentation/' + name + '.js'),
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
          pending.push(next)
        } else if (!dependencies.has(name)) throw Error(path + ': ' + name)
      }
      for (const child of Object.values(node)) visit(child)
    }
    visit(parse(read(path), { ecmaVersion: 'latest', sourceType: 'module' }))
  }
  return visited
}

const root = fileURLToPath(new URL('../', import.meta.url))

test('operational forecast projections have no network, execution or control transport dependency', () => {
  const files = inspect(roots, path => readFileSync(resolve(root, path), 'utf8'))
  for (const name of ['lib/household/state', 'lib/energy/selectedDailyPv', 'server/presentation/forecastLineage']) {
    assert.ok(files.has('src/' + name + '.js'))
  }
})

test('follow imports and re-exports through cycles and reject provider or command paths', () => {
  for (const [code, reason] of [
    ["import { get } from 'node:https'", /node:https/],
    ["export * from 'node:child_process'", /node:child_process/],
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
