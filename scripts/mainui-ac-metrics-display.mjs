import { createHash } from 'node:crypto'

const originalLabelHash = '9026c23bdb68cf93ad643c5e3a6cf3d98b9347442e759af4ddd2b37435f2a2b6'
const originalItems = ['ConextGateway_ACPowerValue', 'ConextGateway_ACTotalCurrentValue']

export function migrateAcMetricsDisplay(original) {
  const config = original?.config
  if (original?.uid !== 'ac-metrics-combined' || original.component !== 'oh-label-card' ||
      Buffer.byteLength(JSON.stringify(original)) > 16384 || config?.action !== 'analyzer' ||
      JSON.stringify(config.actionAnalyzerItems) !== JSON.stringify(originalItems) ||
      typeof config.label !== 'string' || createHash('sha256').update(config.label).digest('hex') !== originalLabelHash) {
    throw Error('Unrecognized AC metrics widget')
  }
  const component = structuredClone(original)
  component.config.label = '=items.AC_Metrics_Display.state'
  return { component }
}
