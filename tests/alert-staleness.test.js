import { beforeEach, afterEach, expect, it, vi } from 'vitest';
import { get } from 'svelte/store';
import { createSSE } from '../src/lib/openhab/sse.js';
import { initOpenhab, stopOpenhab, items, clientReady, itemUpdateEvidence, applySnapshot } from '../src/lib/openhab/store.js';
import { alertContext, consoleAlerts, startStalenessMonitor } from '../src/lib/alerts/alertStore.js';
import { ESSENTIAL_ITEMS, computeStaleEssentials } from '../src/lib/alerts/staleness.js';

const OUT = ESSENTIAL_ITEMS[0].name;
const IN = ESSENTIAL_ITEMS[1].name;
const NOW = Date.parse('2026-09-05T18:00:00Z');
function socReceipt(at = Date.now(), soc = 100) {
  return JSON.stringify({ version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
    recordedAt: at, status: 'valid', reason: 'ok', observedAt: at - 1000,
    scaleObservedAt: at - 1000, validUntil: at + 119000, soc });
}
let stream, stop, snapshot;
class FakeES { static all = []; constructor(url) { this.url = url; FakeES.all.push(this); } close() {} }
function emit(name, suffix, payload) {
  FakeES.all.at(-1).onmessage({ data: JSON.stringify({ topic: `openhab/items/${name}/${suffix}`, payload: JSON.stringify(payload) }) });
}
function healthy(at = Date.now()) {
  return [
    { name: OUT, state: '70', lastStateUpdate: at }, { name: IN, state: '69', lastStateUpdate: at },
    { name: 'BMS_SOC', state: '100', lastStateUpdate: at - 6 * 3600000 },
    { name: 'BMS_SOC_Evidence_JSON', state: socReceipt(at) },
    { name: 'BMS_Comms_Status', state: 'OK' }, { name: 'BMS_DevicePresent', state: '1' },
  ];
}
async function boot(rows = healthy()) {
  snapshot = rows;
  const client = { getAllItems: vi.fn(async () => snapshot), getAllThings: async () => [],
    getItem: vi.fn(async name => snapshot.find(row => row.name === name)) };
  await initOpenhab({ openhabUrl: '', staleBannerSeconds: 90 }, {
    clientFactory: () => client,
    sseFactory: (options) => { stream = createSSE(options); return stream; },
  });
  FakeES.all.at(-1).onopen();
  await vi.advanceTimersByTimeAsync(0);
  return client;
}
const warnings = () => get(consoleAlerts).alerts.filter(a => a.priorityKey === 'telemetry-stale');
beforeEach(() => {
  vi.useFakeTimers(); vi.setSystemTime(NOW); vi.stubGlobal('EventSource', FakeES);
  FakeES.all = []; items.set({}); clientReady.set(false); itemUpdateEvidence.set({});
  alertContext.set({ staleEssentials: [], batteryAlarms: [] }); stop = startStalenessMonitor();
});
afterEach(() => { stop(); stopOpenhab(); stream?.stop(); stream = null; vi.unstubAllGlobals(); vi.useRealTimers(); });

it('does not manufacture boot alarms; an empty successful snapshot warns', async () => {
  expect(warnings()).toEqual([]); await boot([]);
  expect(warnings()).toHaveLength(3);
  expect(warnings().every(a => a.severity === 'warning' && a.shortText.includes('unavailable'))).toBe(true);
  expect(get(consoleAlerts).alerts.some(a => a.priorityKey === 'battery-critical')).toBe(false);
});
it('a scaler heartbeat cannot cure absent atomic acquisition evidence', async () => {
  await boot();
  emit('BMS_SOC_Evidence_JSON', 'statechanged', { value: 'UNDEF' });
  emit('BMS_SOC_LastUpdate', 'statechanged', { value: new Date(Date.now()).toISOString() });
  expect(warnings().map(a => a.id)).toContain('telemetry-stale:BMS_SOC');
});
it('keeps hours of constant SoC healthy using fresh atomic receipts', async () => {
  await boot();
  for (let i = 0; i < 120; i++) {
    vi.advanceTimersByTime(60000); emit('BMS_SOC_Evidence_JSON', 'statechanged', { value: socReceipt() });
    snapshot = healthy();
    for (const name of [OUT, IN]) emit(name, 'stateupdated', { value: '70', lastStateUpdate: Date.now() - 30000 });
    await vi.advanceTimersByTimeAsync(0);
    expect(warnings()).toEqual([]);
  }
  expect(get(items).BMS_SOC).toBe('100');
});
it('subscribes to curated update topics without duplicating temperature values', async () => {
  await boot();
  expect(new URL(FakeES.all[0].url, 'http://fixture').searchParams.get('topics').split(',')).toEqual([
    'openhab/items/*/statechanged', 'openhab/things/*/status', `openhab/items/${OUT}/stateupdated`, `openhab/items/${IN}/stateupdated`,
    'openhab/items/Sun_TimeLeft/stateupdated', 'openhab/items/Sun_NextSeason/stateupdated',
    'openhab/items/Sun_Daylight_Duration/stateupdated', 'openhab/items/Sun_Rise_Start/stateupdated',
    'openhab/items/Sun_Set_End/stateupdated', 'openhab/items/Moon_MoonPhaseName/stateupdated',
    'openhab/items/Sun_SunPhaseName/stateupdated', 'openhab/items/Sun_Position_Elevation/stateupdated',
    'openhab/items/Sun_Azimuth/stateupdated', 'openhab/items/Moon_MoonIllumination/stateupdated',
    'openhab/items/Moon_FullMoon/stateupdated']);
  const seen = vi.fn(); const unsubscribe = items.subscribe(seen); seen.mockClear();
  emit(OUT, 'statechanged', { value: '71' }); emit(OUT, 'stateupdated', { value: '71', lastStateUpdate: '2026-09-05T11:59:59.123456789-06:00[America/Denver]' });
  emit('Other', 'stateupdated', { value: '2', lastStateUpdate: NOW });
  expect(seen).toHaveBeenCalledTimes(1); expect(get(items)[OUT]).toBe('71'); expect(get(itemUpdateEvidence).Other).toBeUndefined(); unsubscribe();
});
it('statechanged cannot cure stale temperatures but equal-value updates can', async () => {
  await boot(healthy(NOW - 16 * 60000)); expect(warnings().map(a => a.id)).toContain(`telemetry-stale:${OUT}`);
  emit(OUT, 'statechanged', { value: '70' }); expect(warnings().map(a => a.id)).toContain(`telemetry-stale:${OUT}`);
  snapshot = healthy(NOW - 877);
  emit(OUT, 'stateupdated', { value: '70', lastStateUpdate: '2026-09-05T11:59:59.123456789-06:00[America/Denver]' });
  await vi.advanceTimersByTimeAsync(0);
  expect(get(itemUpdateEvidence)[OUT]).toEqual({ lastKnown: NOW - 877, available: true, state: '70' }); expect(warnings().map(a => a.id)).not.toContain(`telemetry-stale:${OUT}`);
});
it('retains diagnostic time on invalid REST evidence and ignores older valid REST evidence', async () => {
  await boot();
  async function update(lastStateUpdate) {
    snapshot = healthy().map(row => row.name === OUT ? { ...row, lastStateUpdate } : row);
    // Event clocks are not paired evidence; only this confirming REST row is.
    emit(OUT, 'stateupdated', { value: '70', lastStateUpdate: NOW });
    await vi.advanceTimersByTimeAsync(0);
  }
  await update('bad'); expect(get(itemUpdateEvidence)[OUT]).toEqual({ lastKnown: NOW, available: false, state: '70' });
  await update(NOW - 1); expect(get(itemUpdateEvidence)[OUT]).toEqual({ lastKnown: NOW, available: false, state: '70' });
  await update(NOW); expect(get(itemUpdateEvidence)[OUT]).toEqual({ lastKnown: NOW, available: true, state: '70' });
  await update(undefined); expect(get(itemUpdateEvidence)[OUT].available).toBe(false);
  await update(NOW + 1); expect(get(itemUpdateEvidence)[OUT]).toEqual({ lastKnown: NOW, available: false, state: '70' });
});
it('reconnect requests another snapshot without rejuvenating stale evidence', async () => {
  const client = await boot(healthy(NOW - 16 * 60000)); snapshot = healthy(NOW - 30 * 60000); FakeES.all[0].onerror(); await vi.advanceTimersByTimeAsync(1000); FakeES.all.at(-1).onopen(); await vi.advanceTimersByTimeAsync(0);
  expect(client.getAllItems).toHaveBeenCalledTimes(3); expect(get(itemUpdateEvidence)[OUT].lastKnown).toBe(NOW - 16 * 60000); expect(warnings().map(a => a.id)).toContain(`telemetry-stale:${OUT}`);
  applySnapshot([]); expect(get(itemUpdateEvidence)[OUT]).toEqual({ lastKnown: NOW - 16 * 60000, available: false, state: '70' }); expect(get(items).BMS_SOC_Evidence_JSON).toBeUndefined();
});
it.each([undefined, 'NULL', 'UNDEF', 'bad', socReceipt(NOW - 120000), socReceipt(NOW + 1000)])('warns on unusable or expired atomic evidence %s', async value => {
  await boot(); if (value === undefined) applySnapshot(healthy().filter(row => row.name !== 'BMS_SOC_Evidence_JSON')); else emit('BMS_SOC_Evidence_JSON', 'statechanged', { value });
  expect(warnings().map(a => a.id)).toContain('telemetry-stale:BMS_SOC');
});
it.each([undefined, 'NULL', 'UNDEF', ''])('missing comms %s warns without becoming a critical fault', async value => {
  await boot(); emit('BMS_Comms_Status', 'statechanged', { value: value ?? 'UNDEF' }); expect(warnings().map(a => a.id)).toContain('telemetry-stale:BMS_SOC'); expect(get(consoleAlerts).alerts.some(a => a.priorityKey === 'battery-critical')).toBe(false);
});
it.each([['BMS_Comms_Status', 'FAULT'], ['BMS_DevicePresent', 'OFF']])('explicit %s failure suppresses only redundant battery freshness', async (name, value) => {
  await boot(healthy(NOW - 16 * 60000)); emit(name, 'statechanged', { value }); expect(get(consoleAlerts).alerts.some(a => a.priorityKey === 'battery-critical')).toBe(true); expect(warnings().map(a => a.id)).not.toContain('telemetry-stale:BMS_SOC'); expect(warnings().map(a => a.id)).toContain(`telemetry-stale:${OUT}`);
});
it('checks exact thresholds and stops both reactive and timer updates', async () => {
  await boot(); const evaluate = elapsed => computeStaleEssentials(get(itemUpdateEvidence), NOW + elapsed, { values: get(items), ready: true }).map(a => a.name);
  expect(evaluate(119000 - 1)).not.toContain('BMS_SOC'); expect(evaluate(119000)).toContain('BMS_SOC'); expect(evaluate(15 * 60000)).not.toContain(OUT); expect(evaluate(15 * 60000 + 1)).toContain(OUT);
  stop(); const before = get(alertContext); emit('BMS_Comms_Status', 'statechanged', { value: 'UNDEF' }); vi.advanceTimersByTime(20 * 60000); expect(get(alertContext)).toBe(before);
});
