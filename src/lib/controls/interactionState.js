import { createControlInteractionTransport } from './interactionTransport.js'
let transport = null, subscribers = 0
export const controlPresentation = {
  subscribe(listener) {
    transport ??= createControlInteractionTransport()
    const stop = transport.subscribe(listener); subscribers++
    let stopped = false
    return () => { if (stopped) return; stopped = true; stop(); subscribers--; if (!subscribers) { transport.close(); transport = null } }
  },
}
export function submitInteraction(controlId, commandContract, options) {
  return transport ? transport.submit(controlId, commandContract, options) : Promise.resolve({ phase: 'unknown', reason: 'Interaction transport unavailable' })
}
