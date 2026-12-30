// Isolated fixture for the cross-language comparison. The policy verdict is
// produced by the existing sole owner. No controller, clock, or transport.
import {evaluateShadePolicy, SHADE_POLICY_ITEMS} from '../../src/lib/shades/policyModel.js'

const settings = value => Object.fromEntries(Object.keys(SHADE_POLICY_ITEMS).map(k => [k, value]))
export function fixture(key) {
  const input = {
    sessionId: 'fictional-hardware', generation: 3, sourceGeneration: 'fixture-v3',
    connected: true, override: 'OFF', overrideAuthoritative: true,
    confirmed: settings(true), preferences: settings('ON'), commissioned: true, globalReleased: true
  }
  switch (key) {
    case 'all': break
    case 'private': input.override = 'ON'; break
    case 'unknown': input.overrideAuthoritative = false; break
    case 'resumed': input.generation += 2; break
    case 'reboot': input.sessionId = 'new-session'; break
    case 'paused': input.preferences.kitchen = 'OFF'; break
    case 'unreconciled': input.confirmed.living = false; break
    case 'current': input.commissioned = input.globalReleased = false; break
    case 'default': input.preferences = settings('OFF'); break
    case 'disconnected': input.connected = false; break
    default: throw new Error('unknown simulation')
  }
  return evaluateShadePolicy(input)
}

if (process.argv[1]?.endsWith('/shade-evaluation.mjs')) {
  const names = ['all', 'private', 'unknown', 'resumed', 'reboot', 'paused', 'unreconciled', 'current', 'default', 'disconnected']
  console.log(JSON.stringify(Object.fromEntries(names.map(k => [k, fixture(k)]))))
}
