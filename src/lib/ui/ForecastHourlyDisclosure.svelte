<script>
  import { presentationScope } from '../presentation/state.js'

  let { hours = null, hourlyScope = null, date = null, bundleId = null } = $props()
  let open = $state(false)
  let view = $state(null)

  const hourly = $derived(view?.snapshot?.data)
  const rows = $derived(hourlyScope
    ? hourly?.date === date && hourly?.bundleId === bundleId ? hourly.hours : null
    : hours)

  const activeScope = $derived(open ? hourlyScope : null)
  $effect(() => {
    const scope = activeScope
    if (!scope) return
    const stop = presentationScope(scope).subscribe(value => { view = value })
    return () => {
      stop()
      view = null
    }
  })
</script>

<details bind:open>
  <summary>Hourly forecast</summary>
  {#if open}
    {#if rows}
      {#each rows as hour}
        <p>{hour.label}</p>
      {/each}
    {:else}
      <p role="status">{view?.connection === 'connecting' ? 'Waiting for hourly forecast…' : 'Hourly forecast unavailable.'}</p>
    {/if}
  {/if}
</details>

<style>
  p, summary { font-size: .8rem; }
  p { margin: .3rem 0; }
</style>
