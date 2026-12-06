// Derive the wire view once per source revision, shared by REST and SSE clients.
export function projectedSnapshotSource(snapshots, sourceScope, scope, field, provenanceKeys = null) {
  let previous, projected
  function project(wire) {
    if (wire !== previous) {
      const envelope = JSON.parse(wire)
      envelope.scope = scope
      if (envelope.data) envelope.data = typeof field === 'function' ? field(envelope.data) : { [field]: envelope.data[field] }
      if (provenanceKeys && envelope.provenance) {
        envelope.provenance = Object.fromEntries(provenanceKeys.map(key => [key, envelope.provenance[key]]))
      }
      projected = JSON.stringify(envelope)
      previous = wire
    }
    return projected
  }
  return {
    read() { return project(snapshots.read(sourceScope)) },
    subscribe(scope, listener) {
      return snapshots.subscribe(sourceScope, wire => listener(project(wire)))
    },
  }
}
