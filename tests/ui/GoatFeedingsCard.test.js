// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest';
import { readFileSync } from 'node:fs';
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import(
  '../../node_modules/svelte/src/index-client.js'
));

import GoatFeedingsCard from '../../src/lib/ui/GoatFeedingsCard.svelte';

const source = readFileSync('src/lib/ui/GoatFeedingsCard.svelte', 'utf8');

function installFakeAudioContext() {
  const oscillator = {
    type: '',
    frequency: {
      setValueAtTime: vi.fn(),
      exponentialRampToValueAtTime: vi.fn(),
    },
    connect: vi.fn(),
    start: vi.fn(),
    stop: vi.fn(),
  };
  const gain = {
    gain: {
      setValueAtTime: vi.fn(),
      exponentialRampToValueAtTime: vi.fn(),
    },
    connect: vi.fn(),
  };
  const context = {
    currentTime: 1,
    destination: {},
    resume: vi.fn(() => Promise.resolve()),
    close: vi.fn(() => Promise.resolve()),
    createOscillator: vi.fn(() => oscillator),
    createGain: vi.fn(() => gain),
  };
  Object.defineProperty(window, 'AudioContext', {
    configurable: true,
    value: class {
      constructor() {
        return context;
      }
    },
  });
  return { context, gain, oscillator };
}

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  delete window.AudioContext;
  delete window.webkitAudioContext;
});

describe('GoatFeedingsCard', () => {
  it('renders a truthful read-only feeding summary with the normal feed icon', () => {
    const { container } = render(GoatFeedingsCard, {
      props: { presentation: { feedingText: '2 feedings today', accessibleLabel: 'Goat feedings: 2 feedings today' } },
    });

    expect(screen.getByRole('group', {
      name: 'Goat feedings: 2 feedings today',
    })).toBeInTheDocument();
    expect(container.querySelector('.goat-feed-icon')).toHaveTextContent('🐐');
    expect(container.querySelector('.goat-activation-icon')).toBeNull();
    expect(container.querySelector('button')).toBeNull();
    expect(container.querySelector('[data-recommendation-group]')).toBeNull();
    expect(source).not.toMatch(/sendCommand|getClientOnce/);
  });

  it('renders an honest unavailable count', () => {
    render(GoatFeedingsCard, {
      props: { presentation: null },
    });

    expect(screen.getByText('Feedings unavailable')).toBeInTheDocument();
  });

  it('ignores a cue on initial display and replays only a newly published cue', async () => {
    const view = render(GoatFeedingsCard, {
      presentation: { feedingText: '1 feeding today', activationCue: 'cue-1' },
    });

    expect(view.container.querySelector('.goat-activation-icon')).toBeNull();
    await view.rerender({ presentation: { feedingText: '1 feeding today', activationCue: null } });
    expect(view.container.querySelector('.goat-activation-icon')).toBeNull();
    await view.rerender({ presentation: { feedingText: '2 feedings today', activationCue: 'cue-2' } });
    expect(view.container.querySelector('.goat-activation-icon')).toHaveTextContent('🐐');

    await view.rerender({ presentation: null });
    expect(view.container.querySelector('.goat-activation-icon')).toBeNull();
    await view.rerender({ presentation: { feedingText: '2 feedings today', activationCue: 'cue-2' } });
    expect(view.container.querySelector('.goat-activation-icon')).toBeNull();
    expect(view.container.querySelector('.goat-feed-icon')).toHaveTextContent('🐐');
  });

  it('does not attempt audio before a browser interaction', async () => {
    const { context } = installFakeAudioContext();
    const view = render(GoatFeedingsCard, {
      props: { presentation: { feedingText: '0 feedings today', activationCue: null } },
    });

    await view.rerender({ presentation: { feedingText: '1 feeding today', activationCue: 'cue-1' } });

    expect(context.createOscillator).not.toHaveBeenCalled();
  });

  it('plays one quiet short chime after the first browser interaction', async () => {
    const { context, gain, oscillator } = installFakeAudioContext();
    const view = render(GoatFeedingsCard, {
      props: { presentation: { feedingText: '0 feedings today', activationCue: null } },
    });

    await fireEvent.pointerDown(window);
    await view.rerender({ presentation: { feedingText: '1 feeding today', activationCue: 'cue-1' } });

    expect(context.resume).toHaveBeenCalledTimes(1);
    expect(context.createOscillator).toHaveBeenCalledTimes(1);
    expect(gain.gain.setValueAtTime).toHaveBeenCalledWith(0.025, 1);
    expect(oscillator.start).toHaveBeenCalledWith(1);
    expect(oscillator.stop).toHaveBeenCalledWith(1.25);
    await view.rerender({ presentation: { feedingText: '2 feedings today', activationCue: 'cue-1' } });
    expect(context.createOscillator).toHaveBeenCalledTimes(1);
  });

  it('keeps visual feedback when audio setup fails and disables motion on request', async () => {
    Object.defineProperty(window, 'AudioContext', {
      configurable: true,
      value: class {
        constructor() {
          throw new Error('blocked');
        }
      },
    });
    const view = render(GoatFeedingsCard, {
      props: { presentation: { feedingText: '0 feedings today', activationCue: null } },
    });

    await fireEvent.keyDown(window, { key: 'Enter' });
    await view.rerender({ presentation: { feedingText: '1 feeding today', activationCue: 'cue-1' } });

    expect(view.container.querySelector('.goat-activation-icon')).toHaveTextContent('🐐');
    expect(source).toMatch(/@media \(prefers-reduced-motion: reduce\)/);
    expect(source).toMatch(/\.goat-activation-icon\s*\{\s*animation:\s*none/s);
  });

  it('clears feedback resources on teardown', async () => {
    vi.useFakeTimers();
    const { context } = installFakeAudioContext();
    const view = render(GoatFeedingsCard, {
      props: { presentation: { feedingText: '0 feedings today', activationCue: null } },
    });

    await fireEvent.pointerDown(window);
    await view.rerender({ presentation: { feedingText: '1 feeding today', activationCue: 'cue-1' } });
    expect(vi.getTimerCount()).toBe(0);
    view.unmount();

    expect(context.close).toHaveBeenCalledTimes(1);
    expect(vi.getTimerCount()).toBe(0);
  });
});
