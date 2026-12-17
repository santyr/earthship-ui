// Prepared HTML input constraints. Canonical request owners independently
// validate every submitted value and retain all equipment/policy authority.
export const percentageInput = ({ fractional = false } = {}) => ({ min: 0, max: 100, step: fractional ? 'any' : 1, required: true })
export const percentageAdjustments = () => [
  { id: 'decrease', label: 'Close 5% more', kind: 'step', steps: -5, requiresValue: true },
  { id: 'increase', label: 'Open 5% more', kind: 'step', steps: 5, requiresValue: true },
  { id: 'minimum', label: 'Close fully', kind: 'value', value: '0', requiresValue: false },
  { id: 'maximum', label: 'Open fully', kind: 'value', value: '100', requiresValue: false },
]
export const observedStateInput = () => ({ required: true, options: [{ value: 'open', label: 'Open' }, { value: 'closed', label: 'Closed' }] })
