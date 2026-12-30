// Read a worker fixture through both API generations. Never contact HOME.
import assert from 'node:assert/strict'
import { pathToFileURL } from 'node:url'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { createSharedStateReader } from '../src/server/presentation/sharedStateReader.js'
import { prepareSolarOutlook } from '../src/server/presentation/solarOutlook.js'
import { prepareEnergyForecast } from '../src/server/presentation/energyForecast.js'

const [, , path, at, mode] = process.argv
const now = () => Date.parse(at)
const reader = createSharedStateReader({ path, now })
const supported = mode === 'sunlight'
const options = { nowMs: now(), sharedStateEnabled: true }
try {
  const [core, wire] = await Promise.all([reader.read(), reader.readOriginal()])
  assert.equal(wire, readFileSync(path,'utf8'))
  const projection = prepareSolarOutlook(core, options)
  assert.deepEqual(projection.provenance.bundleId, core.forecast.bundle_id)
  assert.equal(projection.data.automatic_actuation, false)
  assert.equal(projection.provenance.resourceId !== null, supported)
  assert.equal(projection.data.rows.length, 24)
  assert.equal(projection.data.coverage[0].coverage, supported ? '24 / 24 h' : '0 / 24 h')
  assert.equal(prepareSolarOutlook(core, {nowMs: Date.parse(core.forecast.valid_until)}), null)
  const energy = prepareEnergyForecast(core, options)
  assert.ok(energy?.data)
  const previous = process.env.EARTHSHIP_PREVIOUS_UI_TEST_ROOT
  if (previous) {
    const load = name => import(pathToFileURL(resolve(previous, 'src/server/presentation', name + '.js')))
    const prior = (await load('sharedStateReader')).createSharedStateReader({ path, now })
    try {
      const old = await prior.read()
      assert.equal(old.state_id, core.state_id)
      assert.equal(await prior.readOriginal(), wire)
      assert.deepEqual((await load('energyForecast')).prepareEnergyForecast(old, options), energy)
    } finally { prior.close() }
  }
  console.log(JSON.stringify({ prior: !!previous, bytes: Buffer.byteLength(JSON.stringify(projection)), support: supported }))
} finally { reader.close() }
