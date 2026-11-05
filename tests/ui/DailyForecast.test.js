// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import(
  '../../node_modules/svelte/src/index-client.js'
));

import DailyForecast from '../../src/lib/ui/DailyForecast.svelte';

const days = Array.from({ length: 10 }, (_, index) => ({
  date: `2026-07-${String(18 + index).padStart(2, '0')}`,
  label: index === 0 ? 'Today' : `Day ${index + 1}`,
  summary: {
    highF: 80 + index,
    lowF: 50 + index,
    precipPct: index * 5,
    weatherCode: 1,
    pvKwh: 6.4,
  },
  hours: [],
}));

afterEach(cleanup);

describe('DailyForecast', () => {
  it('retains weather symbols while omitting independent PV estimates in shared display', () => {
    const {container}=render(DailyForecast,{props:{days:[days[0]],variant:'home',showPv:false}});
    expect(container.querySelector('.day-icon svg')).toBeTruthy();
    expect(container.textContent).not.toContain('PV ');
    expect(screen.getByRole('button',{name:/Today.*sunny.*high 80 degrees/i})).toBeTruthy();
  });
  it('renders ten native day buttons and emits the selected day', async () => {
    const onselect = vi.fn();
    const { container } = render(DailyForecast, {
      props: { days, variant: 'home', onselect },
    });

    expect(screen.getAllByRole('button')).toHaveLength(10);
    expect(container.querySelector('[data-forecast-variant="home"]')).toBeTruthy();
    await fireEvent.click(screen.getByRole('button', { name: /Day 2/i }));
    expect(onselect).toHaveBeenCalledWith(days[1]);
  });

  it('renders the weather two-column variant and keeps legacy rows activatable', async () => {
    const onselect = vi.fn();
    const legacy = [{ ...days[0], date: null, label: 'Today' }];
    const { container } = render(DailyForecast, {
      props: { days: legacy, variant: 'weather', onselect },
    });

    expect(container.querySelector('[data-forecast-variant="weather"]')).toBeTruthy();
    await fireEvent.click(screen.getByRole('button', { name: /Today/i }));
    expect(onselect).toHaveBeenCalledWith(legacy[0]);
  });

  it('names each button with condition and temperatures while omitting zero precipitation', () => {
    render(DailyForecast, { props: { days: [days[0]], variant: 'home' } });

    expect(screen.getByRole('button', {
      name: /Today.*sunny.*high 80 degrees.*low 50 degrees/i,
    })).toBeTruthy();
    expect(screen.getByRole('button').getAttribute('aria-label')).not.toMatch(/precipitation/);
  });

  it('renders producer-corrected daily temperatures without applying another correction', () => {
    const corrected = [{
      ...days[0],
      summary: { ...days[0].summary, highF: 82.5, lowF: 41 },
    }];
    const { container } = render(DailyForecast, {
      props: { days: corrected, variant: 'home' },
    });

    expect(screen.getByRole('button', {
      name: /Today.*high 83 degrees.*low 41 degrees/i,
    })).toBeTruthy();
    const degree = String.fromCharCode(176);
    expect(container.querySelector('.day-hilo')?.textContent.replace(/\s+/g, ' ').trim())
      .toBe(`83${degree} / 41${degree}`);
  });

  it('renders the rain amount when precipSumIn is positive, in the rain color', () => {
    const wet = [{ ...days[0], summary: { ...days[0].summary, precipSumIn: 0.24 } }];
    const { container } = render(DailyForecast, { props: { days: wet, variant: 'home' } });

    const amount = screen.getByTestId('day-rain-amount');
    expect(amount.textContent).toBe('0.24″');
    expect(amount.getAttribute('style')).toContain('rgb(59, 130, 246)');
    expect(container.querySelectorAll('[data-testid="day-rain-amount"]')).toHaveLength(1);
  });

  it('renders no rain amount when precipSumIn is zero, null, or missing', () => {
    const dry = [
      { ...days[0], summary: { ...days[0].summary, precipSumIn: 0 } },
      { ...days[1], summary: { ...days[1].summary, precipSumIn: null } },
      { ...days[2] },
    ];
    const { container } = render(DailyForecast, { props: { days: dry, variant: 'home' } });

    expect(container.querySelectorAll('[data-testid="day-rain-amount"]')).toHaveLength(0);
    expect(container.textContent).not.toContain('″');
  });
});

it.each(['home','weather'])('shows forecast wind and hides dry-day precipitation in %s',variant=>{
 const dry=[{...days[0],summary:{...days[0].summary,precipSumIn:0},hours:[{windMph:0},{windMph:12.4}]}];
 const {container}=render(DailyForecast,{days:dry,variant});
 expect(screen.getByText('Wind 0–12 mph')).toBeTruthy();
 expect(screen.getByRole('button').getAttribute('aria-label')).toContain('Wind 0–12 mph');
 expect(container.textContent).not.toMatch(/0%|0.00″|Rain unavailable/);
});

it('adds a windy badge beside the sky icon and suppresses amounts below 0.01 inches',()=>{
 const forecast=[{...days[0],summary:{...days[0].summary,precipPct:null,precipSumIn:0.009},hours:[{windMph:25}]}];
 const {container}=render(DailyForecast,{days:forecast});
 expect(container.querySelector('[data-forecast-wind="windy"]')).not.toBeNull();
 expect(container.querySelectorAll('.day-icon svg')).toHaveLength(2);
 expect(screen.getByRole('button').getAttribute('aria-label')).toContain('Windy forecast periods');
 expect(container.textContent).not.toMatch(/0.01″|Rain unavailable/);
});


it('shows cloud-derived Google conditions and rainfall without empty probability/PV placeholders',()=>{
 const google=[{...days[0],summary:{highF:65,lowF:46,precipPct:null,precipSumIn:0.0008,pvKwh:null,weatherCode:null,cloudPct:40,temperatureScope:'remaining',precipitationScope:'remaining'}}];
 const {container}=render(DailyForecast,{days:google});
 expect(container.querySelector('[data-condition-basis="cloud-cover"]')).not.toBeNull();
 expect(container.textContent).not.toContain('<0.01″');expect(container.textContent).not.toContain('remaining');
 expect(container.textContent).not.toContain('PV —');expect(container.textContent).not.toContain('—');
});

it.each(['home', 'weather'])('shows predominant daylight conditions with unchanged rain amounts in %s', (variant) => {
 const forecast = [{ ...days[0], summary: { highF: 65, lowF: 46, precipPct: null, precipSumIn: 0.12, pvKwh: null, weatherCode: null, cloudPct: 90 }, hours: Array.from({ length: 24 }, (_, h) => ({ at: `2026-07-18T${String(h).padStart(2, '0')}:00:00-06:00`, isDay: h>=8&&h<18, cloudPct: h>=8&&h<18?45:100, precipIn: h===2?0.1:h===12?0.02:0 })) }];
 const {container}=render(DailyForecast,{days:forecast,variant});
 expect(container.querySelector('.day-icon').getAttribute('title')).toMatch(/^Partly cloudy/);
 expect(container.querySelector('.day-icon svg')).not.toBeNull();
 expect(screen.getByTestId('day-rain-amount').textContent).toBe('0.12″');
 expect(screen.getByRole('button').getAttribute('aria-label')).toMatch(/Partly cloudy/);
});
