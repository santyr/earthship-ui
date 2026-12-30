// Exercise the real consumer against a disposable worker publication. This
// program only reads the selected local paths explicitly supplied by the test.
import { createSharedStateReader } from '../src/server/presentation/sharedStateReader.js'
import { createForecastInputsReader } from '../src/server/presentation/forecastInputsReader.js'
import { prepareHouseholdAdvice } from '../src/server/presentation/householdAdvice.js'
import assert from 'node:assert/strict'

const [, , path, at] = process.argv
const now = () => Date.parse(at)
const reader = createSharedStateReader({ path, now })
const source = createForecastInputsReader({ coreReader: reader,
  supplementReader: { async read() { return {} }, close() {} } })
try {
  const [{ core, comparison }, other] = await Promise.all([source.read(), source.read()])
  assert.equal(core, other.core)
  assert.equal(comparison, other.comparison)
  const result = prepareHouseholdAdvice(core, now(), comparison)
  if (comparison) {
    const deadline = Date.parse(comparison.hold.valid_until)
    assert.ok(result.nextEvaluationAt <= deadline)
    assert.equal(prepareHouseholdAdvice(core, deadline, comparison).views.all.comparison, undefined)
    assert.equal(prepareHouseholdAdvice(core, now(), { ...comparison, stateId: '0'.repeat(64) }).views.all.comparison, undefined)
  }
  process.stdout.write(JSON.stringify({
    state: result.parents.stateId, at, view: result.views.all, receipt: result.provenance.comparison ?? null,
  }))
} finally {
  source.close()
}
