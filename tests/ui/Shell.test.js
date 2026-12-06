// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import(
  '../../node_modules/svelte/src/index-client.js'
));

vi.mock('../../src/lib/presentation/state.js', async () => {
  const { readable } = await import('svelte/store');
  const offline = { id: 'connection-offline', dedupeKey: 'connection-offline', severity: 'critical',
    shortText: 'openHAB offline', fullText: 'openHAB offline', route: null, activeSince: 1 };
  const alerts = { winner: offline, ordered: [offline], politeText: 'openHAB offline' };
  return {
    presentationScope(name) {
      if (name === 'telemetry-alerts') return readable({ snapshot: { data: { full: alerts, withoutFreshness: alerts } } });
      return readable({ snapshot: null });
    },
  };
});

import Shell from '../../src/lib/ui/Shell.svelte';

describe('bounded target shell', () => {
  afterEach(cleanup);

  it('uses the header alert as the only connection text and marks the current route', () => {
    const { container } = render(Shell);

    expect(container.querySelector('.stale-banner')).toBeNull();
    expect(screen.getAllByText(/openHAB offline/i)).toHaveLength(2);
    for (const home of screen.getAllByRole('button', { name: /Home/i })) {
      expect(home).toHaveAttribute('aria-current', 'page');
    }
    expect(container.querySelector('.shell')).toHaveAttribute('data-bounded-shell');
  });

  it('renders the energy navigation icon as a monochrome outline in both layouts', () => {
    const { container } = render(Shell);
    for (const energy of screen.getAllByRole('button', { name: 'Energy' })) {
      const icon = energy.querySelector('.energy-icon');
      expect(icon).toBeInTheDocument();
      expect(icon).toHaveAttribute('fill', 'none');
      expect(icon).toHaveAttribute('stroke', 'currentColor');
      expect(energy.querySelector('.icon')).not.toHaveTextContent('⚡');
    }
    expect(container.querySelectorAll('.energy-icon')).toHaveLength(2);
  });
});

it('omits Sensors navigation until hardware is installed', () => { render(Shell); expect(screen.queryByRole('button', { name: 'Sensors' })).toBeNull(); });
