<script>
  let { hours } = $props()
  let open = $state(false)
</script>

<details bind:open>
  <summary>Hourly forecast</summary>
  {#if open}
    {#each hours as hour}
      <p>{hour.label}</p>
    {/each}
  {/if}
</details>

<style>
  p, summary { font-size: .8rem; }
  p { margin: .3rem 0; }
</style>
