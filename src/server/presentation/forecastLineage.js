// Only opaque, bounded references leave the validated shared-state reader.
// The forecast input can predate the current observation snapshot.
const digest = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
export function forecastLineage(bundle, products = [], { includeWeather = false } = {}) {
  if (!digest(bundle?.input_snapshot_id) || !digest(bundle.selection_id)
      || !(bundle.scenario_id === 'baseline' || digest(bundle.scenario_id))) return {}
  const references = []
  for (const product of products) {
    if (!product) continue
    const parents = product.parent_ids
    if (product.input_snapshot_id !== bundle.input_snapshot_id || product.scenario_id !== bundle.scenario_id
        || !digest(product.product_id) || !Array.isArray(parents) || parents.length > 16
        || !parents.every(digest) || references.length >= 6) return {}
    references.push({ productId: product.product_id, parentIds: [...parents] })
  }
  const lineage = { scenarioId: bundle.scenario_id, inputSnapshotId: bundle.input_snapshot_id,
    selectionId: bundle.selection_id, products: references }
  if (includeWeather) {
    // Weather has its own selection and parent bound, separate from energy products.
    const weather = bundle.weather
    const parents = weather?.parent_ids
    if (!digest(weather?.weather_id) || weather.input_snapshot_id !== bundle.input_snapshot_id
        || weather.scenario_id !== bundle.scenario_id || !Array.isArray(parents)
        || parents.length < 1 || parents.length > 64 || !parents.every(digest)) return {}
    lineage.weather = { weatherId: weather.weather_id, parentIds: [...parents] }
  }
  return { lineage }
}
