<script>
  import ForecastConditionIcon from './ForecastConditionIcon.svelte';
  import { colors } from './tokens.js';
  let { days = [], variant = 'home', onselect = () => {} } = $props();
</script>

<div class="daily-forecast" data-forecast-variant={variant}>
  {#if days.length === 0}
    <div class="forecast-empty" role="status">Forecast unavailable</div>
  {/if}
  {#each days as day, index (`${day.date ?? 'legacy'}-${day.label}-${index}`)}
    {@const condition = day.condition}
    {@const wind = day.wind}
    {@const rain = day.rain}
    <button
      type="button"
      class="forecast-day"
      class:emphasized={index < 2}
      data-forecast-day={day.date ?? ''}
      aria-label={day.ariaLabel}
      onclick={() => onselect({ date: day.date, label: day.label, detailScope: day.detailScope ?? null })}
    >
      <span class="day-label">{day.label}</span>
      <span class="day-icon" title={condition.label} data-condition-basis={condition.basis}><ForecastConditionIcon {condition} /></span>
      <span class="day-hilo">
        {day.temperatureLabel}
        {#if variant !== 'home' && day.temperatureNote}<small class="range-note">{day.temperatureNote}</small>{/if}
      </span>
      <span class="day-meta">
        {#if wind}<span class="day-wind" title={wind.title}>{wind.text}</span>{/if}
        {#if rain.probability}<span>{rain.probability}</span>{/if}
        {#if rain.amount}
          <span data-testid="day-rain-amount" style="color: {colors.rain}">{rain.amount}</span>
        {/if}
        {#if rain.unavailable}<span>Rain unavailable</span>{/if}
        {#if variant !== 'home' && day.precipitationNote}<small class="range-note" title={day.precipitationTitle}>{day.precipitationNote}</small>{/if}
        {#if day.pvLabel}{#if rain.visible}<span aria-hidden="true"> · </span>{/if}<span data-testid={day.pvTitle ? 'daily-pv-potential' : undefined} title={day.pvTitle ?? undefined}>{day.pvLabel}</span>{/if}
      </span>
    </button>
  {/each}
</div>

<style>
  .daily-forecast {
    display: grid;
    width: 100%;
    height: 100%;
    min-width: 0;
    min-height: 0;
  }

  .forecast-empty {
    grid-column: 1 / -1;
    align-self: center;
    justify-self: center;
    color: #94a3b8;
    font-size: 0.75rem;
  }

  .daily-forecast[data-forecast-variant='home'] {
    grid-template-columns: repeat(10, minmax(max-content, 1fr));
    gap: 0.3rem;
    overflow-x: auto;
    overflow-y: hidden;
    scrollbar-width: thin;
  }

  .daily-forecast[data-forecast-variant='weather'] {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    grid-template-rows: repeat(5, minmax(0, 1fr));
    grid-auto-flow: column;
    gap: 0.14rem 0.55rem;
  }

  .forecast-day {
    min-width: 0;
    min-height: 0;
    border: 1px solid transparent;
    border-radius: 0.45rem;
    background: transparent;
    color: #e6edf3;
    padding: 0.1rem;
    font: inherit;
    cursor: pointer;
  }

  .daily-forecast[data-forecast-variant='home'] .forecast-day {
    display: grid;
    grid-template-rows: repeat(4, minmax(0, auto));
    line-height: 1.1;
    place-items: center;
    text-align: center;
  }

  /* Slightly larger forecast text on the home console for readability. */
  .daily-forecast[data-forecast-variant='home'] .day-label { font-size: 0.74rem; }
  .daily-forecast[data-forecast-variant='home'] .day-hilo { font-size: 0.9rem; }
  .daily-forecast[data-forecast-variant='home'] .day-meta { font-size: 0.64rem; }

  .daily-forecast[data-forecast-variant='weather'] .forecast-day {
    display: grid;
    grid-template-columns:
      minmax(3.5rem, 0.8fr)
      1.2rem
      minmax(4.8rem, 1fr)
      minmax(6.8rem, 1.25fr);
    column-gap: 0.25rem;
    align-items: center;
    text-align: left;
  }

  .forecast-day:hover,
  .forecast-day:focus-visible {
    border-color: #8b5cf6;
    background: rgba(139, 92, 246, 0.1);
    outline: none;
  }

  .day-label {
    min-width: 0;
    overflow: hidden;
    color: #aab4c2;
    font-size: 0.68rem;
    font-variant-caps: small-caps;
    letter-spacing: 0.04em;
    text-overflow: ellipsis;
    text-transform: uppercase;
    white-space: nowrap;
  }

  .day-icon {
    display: grid;
    place-items: center;
    color: #c7cfd9;
  }

  .day-hilo {
    color: #e6edf3;
    font-size: 0.8rem;
    line-height: 1.05;
    font-variant-numeric: tabular-nums;
    font-weight: 600;
    white-space: nowrap;
  }

  .emphasized .day-hilo {
    color: #c4b5fd;
  }

  .range-note { display: block; color: #94a3b8; font-size: .55rem; font-weight: 400; }

  .day-meta {
    color: #94a3b8;
    font-size: 0.58rem;
    line-height: 1.05;
    white-space: nowrap;
  }
  .day-wind { display: block; color: #cbd5e1; }
  .day-meta .range-note { display: inline; margin-left: .2rem; }

  .daily-forecast[data-forecast-variant='weather'] .day-meta {
    font-size: 0.66rem;
  }
</style>
