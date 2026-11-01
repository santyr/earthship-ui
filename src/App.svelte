<script>
  import {currentRoute} from './routes.js';
  import OperationalApp from './OperationalApp.svelte';
  import SharedSummary from './screens/SharedSummary.svelte';
  import SharedWeather from './screens/SharedWeather.svelte';
</script>

{#if $currentRoute === 'shared-summary'}
  <SharedSummary />
{:else if $currentRoute === 'shared-weather'}
  <SharedWeather />
{:else}
  <OperationalApp />
{/if}
