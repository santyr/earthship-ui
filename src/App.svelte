<script>
  import {currentRoute} from './routes.js';
  import OperationalApp from './OperationalApp.svelte';
  import SharedSummary from './screens/SharedSummary.svelte';
  import SharedWeather from './screens/SharedWeather.svelte';
  import SharedSolarRuntime from './screens/SharedSolarRuntime.svelte';
  import SharedSolarTrends from './screens/SharedSolarTrends.svelte';
  import SharedOverviewWeather from './screens/SharedOverviewWeather.svelte';
  import SharedOverviewSolar from './screens/SharedOverviewSolar.svelte';
  import SharedOverviewBitcoin from './screens/SharedOverviewBitcoin.svelte';
  import SharedOverviewFountain from './screens/SharedOverviewFountain.svelte';
  import SharedLightsStatus from './screens/SharedLightsStatus.svelte';
</script>

{#if $currentRoute === 'shared-summary'}
  <SharedSummary />
{:else if $currentRoute === 'shared-earthship'}
  <SharedSummary showTemperature />
{:else if $currentRoute === 'shared-weather'}
  <SharedWeather />
{:else if $currentRoute === 'shared-solar-runtime'}
  <SharedSolarRuntime />
{:else if $currentRoute === 'shared-solar-trends'}
  <SharedSolarTrends />
{:else if $currentRoute === 'shared-overview-battery'}
  <SharedSolarRuntime overview />
{:else if $currentRoute === 'shared-overview-weather'}
  <SharedOverviewWeather />
{:else if $currentRoute === 'shared-overview-solar'}
  <SharedOverviewSolar />
{:else if $currentRoute === 'shared-overview-bitcoin'}
  <SharedOverviewBitcoin />
{:else if $currentRoute === 'shared-overview-fountain'}
  <SharedOverviewFountain />
{:else if $currentRoute === 'shared-lights-status'}
  <SharedLightsStatus />
{:else}
  <OperationalApp />
{/if}
