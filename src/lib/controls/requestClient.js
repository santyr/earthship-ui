import { items as liveItems, getClientOnce } from '../openhab/index.js';
import { recordControlOutcome } from './outcomeStore.js';
import { submitControlRequest as submitProtocol } from './requestProtocol.js';
export { REQUEST_TIMEOUT_MS, BACKGROUND_TIMEOUT_MS, buildRequestPayload } from './requestProtocol.js';

// Browser adapter retained until the explicit-interaction server endpoint is wired.
export function submitControlRequest(control, payloadExtras = {}, deps = {}) {
  return submitProtocol(control, payloadExtras, { client: getClientOnce(), items: liveItems, recordOutcome: recordControlOutcome, ...deps });
}
