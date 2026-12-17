<script>
 import {SHARED_STATE_ENABLED} from '../household/stateModeFlag.js';
 import HouseholdAdvice from './HouseholdAdvice.svelte';
 import LegacyRecommendationPreview from './LegacyRecommendationPreview.svelte';
 let {group,tiny=false}=$props();
</script>
{#if SHARED_STATE_ENABLED}
 {#if group==='ventilation'||group==='shades'}<HouseholdAdvice scope={group} {tiny}/>{/if}
{:else}<LegacyRecommendationPreview {group} {tiny}/>{/if}
