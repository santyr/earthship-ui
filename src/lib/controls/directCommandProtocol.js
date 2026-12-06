import { commandTargetFor } from './catalog.js'

// Shared legacy interpretation: HTTP acceptance is not confirmed equipment state.
// A transport break may have reached OpenHAB, so it never causes a retry.
export async function submitDirectCommand(control, command, { client, signal } = {}) {
  const target = commandTargetFor(control)
  if (!target || !client?.sendCommand) return { status: 'unknown' }
  if (!['ON', 'OFF'].includes(command)) throw TypeError('Explicit binary command required')
  try {
    if (signal?.aborted) throw Error('Command cancelled')
    if (signal) await client.sendCommand(target, command, { signal })
    else await client.sendCommand(target, command)
    return { status: 'accepted' }
  } catch (error) {
    if (/sendCommand\s+\S+\s+\d{3}/.test(String(error?.message || ''))) throw error
    const unknown = new Error('Command outcome unknown')
    unknown.outcomeUnknown = true
    throw unknown
  }
}
