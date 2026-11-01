<script>
  import {currentRoute} from './routes.js';
  import OperationalApp from './OperationalApp.svelte';
  import SharedSummary from './screens/SharedSummary.svelte';
</script>

{#if $currentRoute === 'shared-summary'}
  <SharedSummary />
{:else}
  <OperationalApp />
{/if}
