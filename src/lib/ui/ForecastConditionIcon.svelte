<script>
  import OhIcon from './OhIcon.svelte';
  let {condition, size='1.2rem'}=$props();
</script>

<span class="condition-icon" style:width={size} style:height={size}>
  <OhIcon icon={condition.icon} {size} color={condition.color ?? 'currentColor'} />
  {#if condition.wind}
    <span class="wind-badge" data-forecast-wind={condition.wind.level} title={condition.wind.title} aria-hidden="true">
      <OhIcon icon={condition.wind.icon} size="0.7rem" color={condition.wind.color} />
    </span>
  {/if}
</span>

<style>
  .condition-icon {position:relative;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;}
  .wind-badge {position:absolute;right:-.12rem;bottom:-.12rem;display:inline-flex;border-radius:50%;background:#151b24;}
</style>
