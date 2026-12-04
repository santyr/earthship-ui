<script>
 import {SHARED_STATE_ENABLED} from '../household/stateModeFlag.js';
 import HouseholdAdvice from './HouseholdAdvice.svelte';
 import LegacyDecisionRecommendations from './LegacyDecisionRecommendations.svelte';
 let {scope=null,tiny=false,compact=false,header=false}=$props();
</script>
{#if SHARED_STATE_ENABLED}<HouseholdAdvice {scope} {tiny} {compact} {header}/>{:else}<LegacyDecisionRecommendations {scope} {tiny} {compact} {header}/>{/if}
