import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { describe, expect, it, vi } from 'vitest';

const script = readFileSync(new URL('../../openhab/file-config/automation/js/techo-numbered.js', import.meta.url), 'utf8');
const context = { module: { exports: {} } };
runInNewContext(script, context);
const { parseSample, createTelemetry, originalUpdate } = context.module.exports;

const sampleTime = 1796488857763;
const timeout = 45 * 60 * 1000;
const payload = (time = sampleTime, values = '35.12|21.57|79202|3681') => 'TECHO_ENV|' + time + '|' + values;
const source = 'org.openhab.core.thing$mqtt:topic:959f210d5e:earthship_techo:environment';
const iso = ms => new Date(ms).toISOString();

function harness(time = sampleTime + 1000, devices) {
  const states = new Map();
  const timers = new Map();
  const updates = vi.fn((name, value) => states.set(name, value));
  let started = true;
  let sequence = 0;
  const io = {
    get: name => states.get(name) ?? 'NULL',
    update: updates,
    now: () => time,
    ready: () => started,
    formatTime: iso,
    schedule: (callback, delay) => timers.set(++sequence, { callback, at: time + delay }) && sequence,
    cancel: timer => timers.delete(timer),
    warn: vi.fn(),
  };
  let telemetry;
  return {
    states, timers, updates, warn: io.warn,
    start(ready = true) {
      timers.clear();
      started = ready;
      telemetry = createTelemetry(io, devices);
      telemetry.initialize();
    },
    ready() {
      started = true;
      telemetry.initialize();
    },
    send(body, eventSource = source, itemName = 'Earthship_Techo_Environment') {
      return telemetry.receive(itemName, eventSource, body);
    },
    advance(now) {
      time = now;
      for (const [id, timer] of timers) {
        if (timer.at > time) continue;
        timers.delete(id);
        timer.callback();
      }
    },
  };
}

describe('numbered T-Echo telemetry', () => {
  it('registers the file rule for original updates from just the dedicated channel', () => {
    const rules = [];
    class Clock extends Date {
      static now() { return sampleTime + 1000; }
    }
    const states = new Map();
    const setTimeout = vi.fn();
    const openhab = {
      items: { getItem: name => ({
        state: states.get(name) ?? 'NULL',
        postUpdate: value => states.set(name, value),
      }) },
      osgi: { getService: () => ({ getStartLevel: () => 100 }) },
      rules: { JSRule: rule => rules.push(rule) },
      triggers: {
        GenericEventTrigger: (...configuration) => configuration,
        SystemStartlevelTrigger: level => level,
      },
    };
    runInNewContext(script, {Java: {}, require: () => openhab, Date: Clock, setTimeout});
    const environment = rules.find(rule => rule.id === 'techo_numbered_environment');
    expect(environment.triggers).toEqual([
      ['openhab/items/Earthship_Techo_Environment/state', source, 'ItemStateEvent', 't-echo-1'],
    ]);
    const event = {
      getType: () => 'ItemStateEvent',
      getItemName: () => 'Earthship_Techo_Environment',
      getSource: () => source,
      getItemState: () => payload(),
    };
    environment.execute({raw: new Map([['t-echo-1.event', event]])});
    expect(states.get('TEcho_1_Online')).toBe('ON');
    expect(setTimeout).toHaveBeenCalledWith(expect.any(Function), timeout - 1000);
  });

  it('reads the original scoped openHAB event, retaining its provenance', () => {
    const device = {Input1: {id: 't-echo-1'}};
    const event = {
      getType: () => 'ItemStateEvent',
      getItemName: () => new String('Input1'),
      getSource: () => new String(source),
      getItemState: () => new String(payload()),
    };
    expect(originalUpdate({raw: new Map([['t-echo-1.event', event]])}, device))
      .toEqual(['Input1', source, payload()]);
    const derived = {...event, getType: () => 'ItemStateUpdatedEvent'};
    expect(originalUpdate({raw: new Map([['t-echo-1.event', derived]])}, device)).toEqual([]);
    expect(originalUpdate({itemName: 'Input1', receivedState: payload()}, device)).toEqual([]);
  });

  it('parses the producer sample with explicit units, humidity scaling and source time', () => {
    expect(parseSample(' TECHO_ENV | 1796488857763 | 35.12 | 21.57 | 79202 | 3681 ')).toEqual({
      sampleTime,
      readings: { Temperature: '35.12 °C', Humidity: '21.57 %', Pressure: '792.02 hPa', BatteryVoltage: '3.681 V' },
    });
    const h = harness();
    h.start();
    expect(h.send(payload())).toBe(true);
    expect(h.states.get('TEcho_1_SampleTime')).toBe('2026-12-05T16:40:57.763Z');
    expect(h.states.get('TEcho_1_LastSeen')).toBe(iso(sampleTime + 1000));
    expect(h.states.get('TEcho_1_Online')).toBe('ON');
  });

  it('rejects malformed, nonfinite, out-of-range, future and old backlog samples atomically', () => {
    const h = harness();
    h.start();
    h.updates.mockClear();
    for (const body of ['TECHO_SURVEY|' + sampleTime + '|1|2|3|4', payload().replace('79202|3681', '79202'),
      payload() + '|10', payload(sampleTime / 1000), payload(sampleTime, '35.12|21.57|NaN|3681'),
      payload(sampleTime, '35.12|21.57|Infinity|3681'), payload(sampleTime, '35.12|101|79202|3681'),
      payload(sampleTime, '35.12|21.57|79202|1999'), payload(sampleTime, '35.12|0x20|79202|3681'),
      payload(sampleTime, '|||'), payload(sampleTime + 1001), payload(sampleTime - timeout)]) {
      expect(h.send(body)).toBe(false);
    }
    expect(h.updates).not.toHaveBeenCalled();
    expect(h.warn.mock.calls).toEqual([
      ['T-Echo telemetry ignored (invalid sample)'],
      ['T-Echo telemetry ignored (future sample)'],
      ['T-Echo telemetry ignored (expired sample)'],
    ]);
  });

  it('renews on new timestamps with unchanged readings, ignores replay and keeps missing fields', () => {
    const h = harness();
    h.start();
    h.send(payload());
    h.advance(sampleTime + 60_000);
    h.updates.mockClear();
    expect(h.send(payload())).toBe(false);
    expect(h.send(payload(sampleTime - 1))).toBe(false);
    expect(h.updates).not.toHaveBeenCalled();
    expect(h.send(payload(sampleTime + 10_000, '35.12|21.57|79202|'))).toBe(true);
    expect(h.updates.mock.calls.map(([name]) => name)).toEqual(['TEcho_1_SampleTime', 'TEcho_1_LastSeen']);
    expect(h.states.get('TEcho_1_BatteryVoltage')).toBe('3.681 V');
    h.advance(sampleTime + timeout);
    expect(h.states.get('TEcho_1_Online')).toBe('ON');
    h.advance(sampleTime + 10_000 + timeout);
    expect(h.states.get('TEcho_1_Online')).toBe('OFF');
    expect(h.timers.size).toBe(0);
    expect(h.states.get('TEcho_1_Temperature')).toBe('35.12 °C');
  });

  it('restores status and ordering without renewing receipt time, then expires and recovers', () => {
    const h = harness();
    h.states.set('Earthship_Techo_Environment', payload());
    h.start(false);
    expect(h.send(payload())).toBe(false);
    h.ready();
    expect(h.send(payload())).toBe(false);
    expect(h.states.has('TEcho_1_LastSeen')).toBe(false);
    expect(h.states.get('TEcho_1_Online')).toBe('OFF');

    h.send(payload(sampleTime + 1));
    h.advance(sampleTime + 30_000);
    h.start();
    expect(h.states.get('TEcho_1_Online')).toBe('ON');
    expect(h.send(payload(sampleTime + 1))).toBe(false);
    expect(h.states.get('TEcho_1_LastSeen')).toBe(iso(sampleTime + 1000));
    h.advance(sampleTime + timeout + 1);
    expect(h.states.get('TEcho_1_Online')).toBe('OFF');
    h.states.set('TEcho_1_Online', 'ON');
    h.start();
    expect(h.states.get('TEcho_1_Online')).toBe('OFF');
    expect(h.send(payload(sampleTime + timeout + 1))).toBe(true);
    expect(h.states.get('TEcho_1_Online')).toBe('ON');
  });

  it('isolates timers and sample ordering for two simulated sources and refuses unmatched updates', () => {
    const devices = {
      Input1: {id: 't-echo-1', prefix: 'TEcho_1_', channel: 'channel1', intervalSeconds: 900, missedIntervals: 3},
      Input2: {id: 't-echo-2', prefix: 'TEcho_2_', channel: 'channel2', intervalSeconds: 900, missedIntervals: 3},
    };
    const h = harness(sampleTime + 5000, devices);
    h.start();
    const send = (name, channel, time) => h.send(payload(time), 'org.openhab.core.thing$' + channel, name);
    expect(send('Input1', 'channel1', sampleTime + 2000)).toBe(true);
    expect(send('Input2', 'channel2', sampleTime)).toBe(true);
    expect(send('Input2', 'channel2', sampleTime + 1000)).toBe(true);
    expect(send('Input1', 'channel1', sampleTime + 1000)).toBe(false);
    expect(send('Input1', 'channel2', sampleTime + 3000)).toBe(false);
    expect(send('Input1', 'org.openhab.core.persistence', sampleTime + 3000)).toBe(false);
    expect(send('Unknown', 'channel1', sampleTime + 3000)).toBe(false);
    expect(h.timers.size).toBe(2);
    h.advance(sampleTime + 1000 + timeout);
    expect(h.states.get('TEcho_1_Online')).toBe('ON');
    expect(h.states.get('TEcho_2_Online')).toBe('OFF');
    h.advance(sampleTime + 2000 + timeout);
    expect(h.states.get('TEcho_1_Online')).toBe('OFF');
  });
});
