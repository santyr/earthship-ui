import { createHash } from 'node:crypto'
const hash = value => createHash('sha256').update(value).digest('hex')
const HOUR = 3600000
// Consumer fixtures exercise an already verified core. The Python interop
// fixture covers actual signed-by-digest bytes, including optional products.
export function solarIssue(origin = '2026-12-30T16:00:15.000Z') {
  const at = h => new Date(Date.parse(origin) + h * HOUR).toISOString()
  const common = { origin, input_snapshot_id: hash('input'), scenario_id: 'baseline',
    computed_at: at(0), available_at: at(0), valid_until: at(0.25) }
  const products = []
  const add = (target, entity_id, physical_scope, unit, value, point = false, n = 24) => {
    const resource = products.length < 6
    products.push({ ...common, target, entity_id, physical_scope, unit, quality: 'conditional',
      feature_set_id: hash(resource ? 'sun' : target), configuration_id: hash(entity_id),
      product_id: hash(target + origin), model_id: resource ? 'site_resource_glazing_v1' : 'fixture',
      parent_ids: resource ? ['receiver','weather','geometry','horizon'].map(hash) : [hash('issue')],
      temporal_kind: point ? 'point' : 'interval_total', initial_value: target === 'reported_soc' ? 70 : null,
      horizon_end: at(n), intervals: Array.from({length:n}, (_,i) => ({ start:at(i), end:at(i+1),
        value: typeof value === 'number' ? value : value(i) })) })
  }
  add('horizontal_irradiation','site','provider_horizontal','kWh_m2',0.25)
  add('array_irradiation','pv_array','array_plane','kWh_m2',0.38)
  add('direct_sun_duration','site','visible_beam','s', i => i < 6 ? 2730 : 0)
  add('glass_irradiation','front_glazing','glass_plane','kWh_m2',0.41)
  add('unshaded_heat','front_glazing','solar_heat_potential','kWh_th',i => i < 8 ? 10 : 0)
  add('partial_heat_lower','front_glazing','estimated_opening_no_covered_gain','kWh_th',i => i < 8 ? 7.5 : 0)
  add('potential_pv','pv_array','array_dc','kWh',i => i < 7 ? 2.5 : 0)
  add('captured_pv','pv_array','modeled_capture','kWh',i => i < 7 ? 2 : 0)
  add('household_demand','household','inverter_ac_output','kWh',0.5)
  add('reported_soc','battery_bank','nominal_storage','percent',i => i < 7 ? 73 + i * 3 : 91 - (i-6) * 1.5,true)
  add('air_temperature','hallway','model_state','degF',i => i < 7 ? 70 + i : 76 - (i-6) * .4,true)
  add('mass_temperature','mass_proxy','model_state','degF',73,true)
  return { state_id:hash('state'), forecast:{ ...common, products, bundle_id:hash('bundle'),
    selection_id:hash('selection'), component_status:{site_sunlight:{available:true}, solar_heat:{available:true}},
    weather:{ ...common, native_forecast_id:hash('weather'), parent_ids:[hash('source')],
      known_at:at(-1), weather_id:hash('published') } } }
}
