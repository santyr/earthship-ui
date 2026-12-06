import { prepareControlPresentation } from './presentation.js'
import { createControlCommandClient } from './commandClient.js'
import { createControlResultEvents } from './resultEvents.js'
import { createControlResultFeed } from './resultFeed.js'
import { createControlInteractionTickets } from './interactionTickets.js'
import { createControlInteractionHttp } from './http.js'

// Mounted by the existing household server, not a separate service. Constructing
// this runtime does not open SSE or submit commands; those follow an explicit
// ticketed interaction. The controls producer owns shared read-only acquisition.
export function createControlInteractionRuntime({ reader, resultReader, upstream, authorization, releaseMode = 'maintenance', fetchImpl, telemetrySnapshot = () => null }) {
  const transport = { upstream, authorization, ...(fetchImpl ? { fetchImpl } : {}) }
  const client = createControlCommandClient({ ...transport, releaseMode })
  const events = createControlResultEvents(transport)
  const items = createControlResultFeed({ reader: resultReader, events })
  const owner = createControlInteractionTickets({ reader, client, items, releaseMode })
  const http = createControlInteractionHttp({ owner, presentation: ticketIds => prepareControlPresentation({ ticketIds, owner, telemetry: telemetrySnapshot() }) })
  return { middleware: http.middleware,
    close() { http.close(); owner.close(); items.close(); events.close(); client.close() },
    get statistics() { return { http: http.statistics, owner: owner.statistics, results: items.statistics, events: events.statistics, commands: client.statistics } },
  }
}
