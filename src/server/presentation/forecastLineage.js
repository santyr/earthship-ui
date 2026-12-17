// Only opaque, bounded references leave the validated shared-state reader.
// The forecast input can predate the current observation snapshot.
const digest = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
export function forecastLineage(bundle, products = []) {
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
  return { lineage: { scenarioId: bundle.scenario_id, inputSnapshotId: bundle.input_snapshot_id,
    selectionId: bundle.selection_id, products: references } }
}
