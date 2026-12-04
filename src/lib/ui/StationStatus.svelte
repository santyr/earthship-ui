<script>
  // All station status, date formatting and forecast availability are prepared
  // by the server. A disconnected transport supplies no apparently fresh data.
  let { presentation } = $props();
</script>

{#if presentation?.connection !== 'connected' || !presentation?.snapshot?.data}
  <div class="station-status" data-station-status="unavailable">
    <p class="station-heading" role="status">Local weather station unavailable</p>
    <p>Waiting for station status.</p>
  </div>
{:else if presentation.snapshot.data.visible}
  <div class="station-status" data-station-status={presentation.snapshot.data.status}>
    <p class="station-heading" role="status">{presentation.snapshot.data.heading}</p>
    {#if presentation.snapshot.data.detailsVisible}
      <p>
        {#if presentation.snapshot.data.lastReceivedLabel}
          Last received <time datetime={presentation.snapshot.data.reception}>{presentation.snapshot.data.lastReceivedLabel}</time>.
        {:else}
          {presentation.snapshot.data.message}
        {/if}
        {#if presentation.snapshot.data.forecastMessage} {presentation.snapshot.data.forecastMessage}{/if}
      </p>
    {/if}
  </div>
{/if}

<style>
  .station-status{font-size:.72rem;line-height:1.35;color:#94a3b8;max-width:100%;}
  p{margin:.15rem 0;}.station-heading{color:#fbbf24;font-weight:600;}
</style>
