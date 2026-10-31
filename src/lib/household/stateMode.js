import {readable} from 'svelte/store';
import {householdState,householdStateClock} from './stateStore.js';
// Build-time rollback flag. No fallback to a differently selected legacy product
// once the shared mode has been selected. Installation remains a release gate.
export const SHARED_STATE_ENABLED=import.meta.env.VITE_HOUSEHOLD_SHARED_STATE==='true';
export const operationalHouseholdState=SHARED_STATE_ENABLED?householdState:readable(null);
export {householdStateClock};
