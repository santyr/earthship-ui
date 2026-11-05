<script>
  import { dailyPvRaw, dailyPvClock } from '../energy/dailyPvState.js';
  import { parseDailyPvPotential, dailyPvForDate } from '../energy/dailyPvPotential.js';
  const dailyPv = $derived(showPv ? parseDailyPvPotential($dailyPvRaw, { nowMs: $dailyPvClock }) : null);
  import ForecastConditionIcon from './ForecastConditionIcon.svelte';
  import { colors } from './tokens.js';
  import { forecastCondition, forecastWind, forecastPrecipitation } from '../weather/presentation.js';

  let { days = [], variant = 'home', showPv = true, onselect = () => {} } = $props();

  const value = (raw, suffix = '') => (
    typeof raw === 'number' && Number.isFinite(raw) ? `${Math.round(raw)}${suffix}` : '—'
  );

  function pvTitle(pv) {
    if (dailyPv?.schema === 'earthship-daily-pv-potential/v5') return `Selected interval array DC potential before battery acceptance and demand limits; ${pv.scope === 'remaining' ? 'remaining day' : 'full day'}, ${pv.fromAt} through ${pv.throughAt}. Bundle ${dailyPv.bundleId}.`;
    if (dailyPv?.schema === 'earthship-daily-pv-potential/v4') {
      const adjusted = ['native_components_only', 'mixed_native_and_raw_fallback'].includes(pv.calibrationScope);
      return 'Experimental native solar components; ' + (adjusted ? 'electrical adjustment on native segments only; raw fallback segments unchanged. ' : 'raw component or total-only fallback. ')
        + 'Provisional array DC potential before battery acceptance and demand limits; ' + pv.fromAt + ' through ' + pv.throughAt + '.';
    }
    return `${pv.calibrationScope && pv.calibrationScope !== 'none' ? dailyPv?.schema === 'earthship-daily-pv-potential/v3' ? 'Provisional, empirically adjusted in supported solar positions; ' : 'Provisional, empirically adjusted over the next 24 hours; ' : 'Provisional ' }array DC potential before battery acceptance and demand limits; ${pv.fromAt} through ${pv.throughAt}.`;
  }

  const accessibleName = (day) => [
    day.label,
    ...(dailyPvForDate(dailyPv, day.date) ? [`PV potential ${dailyPvForDate(dailyPv, day.date).potentialKwh.toFixed(1)} kilowatt hours`] : []),
    forecastCondition({ ...day.summary, isDay: true, hours: day.hours ?? [] }).label,
    day.summary.temperatureScope === 'remaining' ? 'remaining hours' : 'full day',
    `high ${value(day.summary.highF, ' degrees')}`,
    `low ${value(day.summary.lowF, ' degrees')}`,
    ...(forecastWind(day.hours) ? [forecastWind(day.hours).text] : []),
    ...(forecastPrecipitation(day.summary).visible ? [`precipitation ${forecastPrecipitation(day.summary).text}`] : []),
    ...(forecastPrecipitation(day.summary).visible && day.summary.precipitationScope === 'remaining' ? ['precipitation covers remaining complete hours'] : []),
  ].join(', ');
</script>

<div class="daily-forecast" data-forecast-variant={variant}>
  {#if days.length === 0}
    <div class="forecast-empty" role="status">Forecast unavailable</div>
  {/if}
  {#each days as day, index (`${day.date ?? 'legacy'}-${day.label}-${index}`)}
    {@const condition = forecastCondition({ ...day.summary, isDay: true, hours: day.hours ?? [] })}
    {@const pv = dailyPvForDate(dailyPv, day.date)}
    {@const wind = forecastWind(day.hours)}
    {@const rain = forecastPrecipitation(day.summary)}
    <button
      type="button"
      class="forecast-day"
      class:emphasized={index < 2}
      data-forecast-day={day.date ?? ''}
      aria-label={accessibleName(day)}
      onclick={() => onselect(day)}
    >
      <span class="day-label">{day.label}</span>
      <span class="day-icon" title={condition.label} data-condition-basis={condition.basis}><ForecastConditionIcon {condition} /></span>
      <span class="day-hilo">
        {value(day.summary.highF, '°')} / {value(day.summary.lowF, '°')}
        {#if variant !== 'home' && day.summary.temperatureScope === 'remaining'}<small class="range-note">remaining</small>{/if}
      </span>
      <span class="day-meta">
        {#if wind}<span class="day-wind" title={wind.title}>{wind.text}</span>{/if}
        {#if rain.probability}<span>{rain.probability}</span>{/if}
        {#if rain.amount}
          <span data-testid="day-rain-amount" style="color: {colors.rain}">{rain.amount}</span>
        {/if}
        {#if rain.unavailable}<span>Rain unavailable</span>{/if}
        {#if rain.visible && variant !== 'home' && day.summary.precipitationScope === 'remaining'}<small class="range-note" title={`Rain forecast from ${day.summary.precipitationFromAt} through ${day.summary.precipitationThroughAt}`}>remaining</small>{/if}
        {#if pv}{#if rain.visible}<span aria-hidden="true"> · </span>{/if}<span data-testid="daily-pv-potential" title={pvTitle(pv)}>PV {pv.potentialKwh.toFixed(1)} kWh</span>
        {:else if showPv && day.summary.pvKwh !== null}{#if rain.visible}<span aria-hidden="true"> · </span>{/if}<span>PV {value(day.summary.pvKwh, ' kWh')}</span>{/if}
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
