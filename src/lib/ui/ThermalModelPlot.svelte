<script>
  let { presentation: plot = null } = $props();
  const WIDTH = 720, HEIGHT = 220, LEFT = 34, RIGHT = 12, TOP = 20, BOTTOM = 28;
</script>

{#if plot}
  <svg
    class="thermal-model-plot"
    viewBox="0 0 {WIDTH} {HEIGHT}"
    preserveAspectRatio="xMidYMid meet"
    role="img"
    aria-label="Observed hallway and mass temperatures with forecast hallway and mass temperatures, forecast interval, and typed action markers"
  >
    <line class="axis" x1={LEFT} y1={HEIGHT - BOTTOM} x2={WIDTH - RIGHT} y2={HEIGHT - BOTTOM} />
    <line class="axis" x1={LEFT} y1={TOP} x2={LEFT} y2={HEIGHT - BOTTOM} />
    <text class="axis-label" x={LEFT} y={HEIGHT - 7}>{plot.startLabel}</text>
    <text class="axis-label end" x={WIDTH - RIGHT} y={HEIGHT - 7}>{plot.endLabel}</text>
    <text class="axis-label" x="2" y={TOP + 4}>{plot.highLabel}</text>
    <text class="axis-label" x="2" y={HEIGHT - BOTTOM}>{plot.lowLabel}</text>

    {#if plot.uncertaintyMode === 'continuous'}
      {#each plot.intervals as interval}
        <polygon
          data-series="forecast-interval"
          points={interval}
          class="interval"
        />
      {/each}
    {:else if plot.uncertaintyMode === 'calibrated_targets'}
      {#each plot.calibratedTargets as row}
        <g data-series="forecast-target-interval" class="target-interval">
          <title>90% nominal hallway interval</title>
          <line x1={row.x} x2={row.x} y1={row.low} y2={row.high} />
          <line x1={row.left} x2={row.right} y1={row.low} y2={row.low} />
          <line x1={row.left} x2={row.right} y1={row.high} y2={row.high} />
        </g>
      {/each}
    {/if}

    {#each plot.observedSegments as segment}
      <polyline data-series="observed-hallway" points={segment.hallway} class="line observed hallway" />
      <polyline data-series="observed-mass" points={segment.mass} class="line observed mass" />
    {/each}
    {#each plot.forecastSegments as segment}
      <polyline data-series="forecast-hallway" points={segment.hallway} class="line forecast hallway" />
      <polyline data-series="forecast-mass" points={segment.mass} class="line forecast mass" />
    {/each}

    {#each plot.observedPoints as row}
      <circle data-point="observed" cx={row.x} cy={row.y} r="2.4" class="point observed" />
    {/each}
    {#each plot.forecastPoints as row}
      <circle data-point="forecast" cx={row.x} cy={row.y} r="2.4" class="point forecast" />
    {/each}

    {#each plot.actions as marker, index (`${marker.action}-${index}`)}
      <g data-action={marker.action} class="action-marker">
        <title>{marker.label}</title>
        <line x1={marker.x} y1={TOP} x2={marker.x} y2={HEIGHT - BOTTOM} />
        <circle cx={marker.x} cy={TOP + 5} r="4" />
      </g>
    {/each}

    <g class="legend" aria-hidden="true">
      <text x={LEFT + 8} y={TOP + 13}>Hallway</text>
      <text x={LEFT + 72} y={TOP + 13}>Mass</text>
      <text x={LEFT + 112} y={TOP + 13}>solid observed · dashed forecast</text>
    </g>
  </svg>
{:else}
  <p class="empty">No thermal model series available</p>
{/if}

<style>
  .thermal-model-plot {
    display: block;
    width: 100%;
    max-height: 13rem;
    color: #6b7280;
  }
  .axis {
    stroke: #303846;
    stroke-width: 1;
  }
  .axis-label,
  .legend text {
    fill: #6b7280;
    font-size: 10px;
  }
  .axis-label.end {
    text-anchor: end;
  }
  .interval {
    fill: #38bdf8;
    opacity: 0.12;
  }
  .target-interval line {
    stroke: #38bdf8;
    stroke-width: 1.5;
  }
  .line {
    fill: none;
    stroke-linecap: round;
    stroke-linejoin: round;
    stroke-width: 2;
  }
  .line.hallway {
    stroke: #e6edf3;
  }
  .line.mass {
    stroke: #c2703d;
  }
  .line.forecast {
    stroke-dasharray: 6 4;
  }
  .point.observed {
    fill: #e6edf3;
  }
  .point.forecast {
    fill: #38bdf8;
  }
  .action-marker line {
    stroke: #a78bfa;
    stroke-width: 1;
    stroke-dasharray: 2 3;
    opacity: 0.65;
  }
  .action-marker circle {
    fill: #a78bfa;
  }
  .empty {
    margin: 0;
    color: #6b7280;
    font-size: 0.72rem;
  }
</style>
