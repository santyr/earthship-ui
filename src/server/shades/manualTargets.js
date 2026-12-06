import { createHash } from 'node:crypto'
import { percentageInput } from '../presentation/inputConstraints.js'
export const manualTargetContract = (installation, target) => createHash('sha256').update(JSON.stringify([installation.contextId, target.slots])).digest('hex')
export function prepareManualTargets(installation, targets) {
  return targets.map(target => ({ id: target.id, label: target.label, individual: target.individual,
    countLabel: `${target.slots.length} eligible · uncommissioned and unreleased slots excluded`,
    contract: manualTargetContract(installation, target),
    operations: ['UP','DOWN','STOP'].filter(command => target.slots.every(slot => slot.operations.includes(command))),
    percentage: target.slots.every(slot => slot.percentage), percentageInput: percentageInput() }))
}
