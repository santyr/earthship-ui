import test from 'node:test'
import assert from 'node:assert/strict'
import { prepareShadeObservations } from '../src/server/presentation/shadeObservations.js'

const at = seconds => new Date(Date.UTC(2026, 11, 29, 12, 0, seconds)).toISOString()
function render(basis, overrides = {}, seconds = 10) {
  const row = {
    shade_id: 'shade-1', zone: 'living', epoch: 'install-1',
    native_position: 70, native_convention: 'closed_100', position_open_pct: 30,
    movement: 'stopped', origin: 'unknown', quality: 'qualified', feedback_basis: basis,
    observed_at: at(0), received_at: at(2), available_at: at(5), valid_until: at(60),
    time_basis: 'source_observed', ...overrides
  }
  return prepareShadeObservations(JSON.stringify({
    schema: 'earthship-shade-observations/v1', generated_at: at(5),
    observations: [row], automatic_actuation: false
  }), { nowMs: Date.parse(at(seconds)) })
}

test('distinguish controller and travel estimates from observed positions', () => {
  for (const basis of ['controller_estimate', 'travel_time_estimate']) {
    const view = render(basis)
    assert.match(view.data.rows[0].description, /^Estimated 30% open/)
    assert.equal(view.provenance.automaticActuation, false)
  }
  assert.match(render('independent_position').data.rows[0].description, /^30% open/)
  assert.match(render('controller_estimate', {}, 60).data.rows[0].description, /^Position unavailable/)
  assert.match(render('independent_position', { position_open_pct: null }).data.rows[0].description, /^Position unavailable/)
  for (const basis of ['preview', 'autoupdate', 'command']) assert.equal(render(basis), null)
})
