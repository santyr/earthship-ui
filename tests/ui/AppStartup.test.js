// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
vi.mock('../../src/routes.js', async () => {
  const { readable } = await import('svelte/store');
  return { currentRoute: readable('startup-test'), navigate: vi.fn() };
});
vi.mock('../../src/lib/controls/interactionState.js', async () => {
  const { readable } = await import('svelte/store');
  return { controlPresentation: readable({ connection: 'idle', snapshot: null }), submitInteraction: vi.fn() };
});

import App from '../../src/App.svelte';

class TestSource extends EventTarget {
  static instances = [];
  constructor(url) {
    super();
    this.url = url;
    TestSource.instances.push(this);
  }
  close() { this.closed = true; }
  snapshot(scope, data) {
    const event = new Event('presentation');
    event.data = JSON.stringify({ schema: 'earthship-presentation/v1', scope,
      epoch: 'fixture', revision: 1, status: 'available', data });
    this.dispatchEvent(event);
  }
}
async function stream() {
  await waitFor(() => expect(TestSource.instances.some(source => !source.closed)).toBe(true));
  return TestSource.instances.findLast(source => !source.closed);
}

beforeEach(() => {
  TestSource.instances = [];
  vi.stubGlobal('EventSource', TestSource);
  vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it('recovers the prepared connection view after a transient startup stream error', async () => {
  render(App);
  const initial = await stream();
  expect(initial.url).toContain('connection-status');
  initial.dispatchEvent(new Event('error'));
  await tick();
  expect(initial.closed).toBe(true);
  expect(screen.getByRole('img', { name: /openHAB connection: (unavailable|connecting)/ })).toBeTruthy();

  const retry = await stream();
  expect(retry).not.toBe(initial);
  retry.snapshot('connection-status', { text: 'live', color: '#22c55e', label: 'openHAB connection: live' });
  await tick();
  expect(screen.getByRole('img', { name: 'openHAB connection: live' })).toBeTruthy();
});

it('closes the shared prepared stream when the application is destroyed', async () => {
  const view = render(App);
  const source = await stream();
  expect(source.url).toContain('telemetry-alerts');
  expect(TestSource.instances.filter(instance => !instance.closed)).toHaveLength(1);
  view.unmount();
  expect(TestSource.instances.every(instance => instance.closed)).toBe(true);
});
