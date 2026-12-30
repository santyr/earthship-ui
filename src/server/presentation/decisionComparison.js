const local = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', weekday: 'short',
  hour: 'numeric', minute: '2-digit', timeZoneName: 'short' })
const format = at => local.format(Date.parse(at))

function description(values) {
  const lines = []
  if (values.ac != null) lines.push(values.ac.toFixed(2) + ' kWh AC over the hour')
  if (values.air != null) lines.push(values.air.toFixed(1) + ' °F in the hallway at the end')
  if (values.soc != null) lines.push(values.soc.toFixed(1) + '% battery at the end')
  return lines.join(' · ') || 'No matching forecast values'
}

export function prepareComparison(state, review, nowMs) {
  if (!review || review.stateId !== state?.state_id) return null
  const { hold, alternative: other } = review
  const expires = Math.min(Date.parse(hold.valid_until), Date.parse(state.advisories.valid_until))
  if (!(Date.parse(review.confirmedAt) <= nowMs && nowMs < expires) ||
    state.advisories.outlook?.status === 'actual_critical' ||
    state.applicability.products?.advisories?.available === false) return null
  const illustration = other.status === 'illustration'
  const assumed = hold.assumptions
  if (illustration && (assumed?.source !== 'isolated_fixture' ||
      ![assumed.minutes_in_baseline, assumed.minutes_proposed, assumed.watts, assumed.cooling_f_per_hour]
        .every(Number.isFinite))) return null
  const values = { ...hold.values }
  for (const [key, name] of Object.entries({ ac: 'household_demand', air: 'air_temperature', soc: 'reported_soc' })) {
    if (state.applicability.products?.[name]?.available === false) {
      if (illustration) return null
      values[key] = null
    }
  }
  const label = illustration ? 'Fan example · simulation only' : other.status === 'revoked'
    ? 'Comparison withdrawn' : 'Fan comparison withheld'
  const reason = illustration ? 'Assume ' + assumed.watts + ' W and ' + assumed.cooling_f_per_hour +
    ' °F of cooling per hour. Compare ' + assumed.minutes_in_baseline + ' minutes with ' +
    assumed.minutes_proposed + ' minutes. Battery savings are unknown.'
    : other.status === 'revoked' ? 'Conditions changed or the original inputs are missing. The issued forecast is unchanged.'
      : other.reason === 'paired_effect_unavailable' ? 'The effect on both power and temperature is unknown.'
        : 'We need measured fan run time, power and temperature response before comparing a change.'
  const view = { label, window: format(hold.start) + ' – ' + format(hold.end),
    baseline: description(values), reason, review: 'Recheck by ' + format(new Date(expires).toISOString()),
    alternative: illustration ? description(other.values) : values.ac != null && other.values.ac != null
      ? 'Electrical example only · ' + description(other.values) : null }
  return { view, expires, provenance: { evidenceId: review.evidenceId, confirmedAt: review.confirmedAt,
    comparisonId: other.comparison_id, holdId: hold.comparison_id, scenarioId: other.scenario_id,
    parentId: hold.parent_id, validUntil: hold.valid_until } }
}
