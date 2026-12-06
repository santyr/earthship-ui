import {readable} from 'svelte/store';
import {SHARED_STATE_ENABLED,householdStateClock} from '../household/stateMode.js';
import { createRecommendationState } from '../household/recommendationState.js';
import { loadCalibratedEnergy } from '../household/observationClient.js';
const shared = SHARED_STATE_ENABLED ? {raw:readable(null),clock:householdStateClock} : createRecommendationState({ load: loadCalibratedEnergy });
export const calibratedForecastRaw = shared.raw;
