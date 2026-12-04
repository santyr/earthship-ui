import {readable} from 'svelte/store';
import {householdState,householdStateClock} from './stateStore.js';
// Build-time rollback flag. No fallback to a differently selected legacy product
// once the shared mode has been selected. Installation remains a release gate.
import {SHARED_STATE_ENABLED} from './stateModeFlag.js';
export {SHARED_STATE_ENABLED};
export const operationalHouseholdState=SHARED_STATE_ENABLED?householdState:readable(null);
export {householdStateClock};
