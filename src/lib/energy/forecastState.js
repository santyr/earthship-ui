import {readable} from 'svelte/store';
import {SHARED_STATE_ENABLED,householdStateClock} from '../household/stateMode.js';
import { createRecommendationState } from '../household/recommendationState.js';
import { loadEnergyObservation } from '../household/observationClient.js';
// Reuse the bounded, subscriber-owned GET transport and cleanup policy.
const shared = SHARED_STATE_ENABLED ? {raw:readable(null),clock:householdStateClock} : createRecommendationState({ load: loadEnergyObservation });
export const energyForecastRaw = shared.raw;
export const energyForecastClock = shared.clock;
