'use strict';

const DEVICES = {
  Earthship_Techo_Environment: {
    id: 't-echo-1',
    prefix: 'TEcho_1_',
    channel: 'mqtt:topic:959f210d5e:earthship_techo:environment',
    intervalSeconds: 900,
    missedIntervals: 3,
  },
};

const FIELDS = [
  {name: 'Temperature', unit: '°C', min: -40, max: 85, scale: 1},
  {name: 'Humidity', unit: '%', min: 0, max: 100, scale: 1},
  {name: 'Pressure', unit: 'hPa', min: 30000, max: 110000, scale: 100},
  {name: 'BatteryVoltage', unit: 'V', min: 2000, max: 5000, scale: 1000},
];
const NUMBER = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i;

function parseSample(payload) {
  if (typeof payload !== 'string' || payload.length > 256) return null;
  const [kind, timestamp, ...parts] = payload.split('|').map(part => part.trim());
  if (kind !== 'TECHO_ENV' || !/^\d{13}$/.test(timestamp) || parts.length !== FIELDS.length) return null;

  const sampleTime = Number(timestamp);
  if (sampleTime < 1000000000000) return null;
  const readings = {};
  for (const [index, {name, unit, min, max, scale}] of FIELDS.entries()) {
    const raw = parts[index];
    if (raw === '') continue; // The decoder omits sensor fields marked absent.
    const value = Number(raw);
    if (!NUMBER.test(raw) || !Number.isFinite(value) || value < min || value > max) return null;
    readings[name] = value / scale + ' ' + unit;
  }
  return Object.keys(readings).length ? {sampleTime, readings} : null;
}

function channelSource(channel) {
  return 'org.openhab.core.thing$' + channel;
}

function originalUpdate(event, devices) {
  // openHAB 5.2.3 drops the source from derived ItemStateUpdatedEvent objects.
  // The original ItemStateEvent retains it, including on unchanged updates.
  for (const device of Object.values(devices)) {
    const raw = event?.raw?.get?.(device.id + '.event');
    if (raw && String(raw.getType()) === 'ItemStateEvent') {
      return [String(raw.getItemName()), String(raw.getSource()), String(raw.getItemState())];
    }
  }
  return [];
}

function createTelemetry(io, devices = DEVICES) {
  const deviceStates = new Map();
  const lastWarning = new Map();

  function reject(reason) {
    const now = io.now();
    if (!lastWarning.has(reason) || now - lastWarning.get(reason) >= 60_000) {
      lastWarning.set(reason, now);
      io.warn('T-Echo telemetry ignored (' + reason + ')');
    }
    return false;
  }

  function updateOnline(device, state) {
    if (state.timer !== undefined) io.cancel(state.timer);
    const now = io.now();
    const online = state.sampleTime > 0 && state.sampleTime <= state.seen && state.seen <= now
      && state.deadline > now;
    const item = device.prefix + 'Online';
    const value = online ? 'ON' : 'OFF';
    if (state.online !== value || io.get(item) !== value) io.update(item, value);
    state.online = value;
    // Only the current deadline may change this device's status.
    const version = ++state.timerVersion;
    state.timer = online ? io.schedule(() => {
      if (state.timerVersion !== version) return;
      state.timer = undefined;
      updateOnline(device, state);
    }, state.deadline - now) : undefined;
  }

  function initialize() {
    if (!io.ready()) return;
    for (const [input, device] of Object.entries(devices)) {
      if (deviceStates.has(device.id)) continue;
      const sampleTime = Date.parse(io.get(device.prefix + 'SampleTime')) || 0;
      const seen = Date.parse(io.get(device.prefix + 'LastSeen')) || 0;
      const rawTime = parseSample(io.get(input))?.sampleTime || 0;
      const now = io.now();
      const timeout = device.intervalSeconds * device.missedIntervals * 1000;
      const state = {
        // A retained raw sample may seed ordering, but it cannot start freshness.
        watermark: Math.max(sampleTime <= now ? sampleTime : 0, rawTime <= now ? rawTime : 0),
        sampleTime, seen, deadline: sampleTime + timeout, timeout, timerVersion: 0,
      };
      deviceStates.set(device.id, state);
      updateOnline(device, state);
    }
  }

  function receive(input, source, payload) {
    const device = Object.hasOwn(devices, input) ? devices[input] : undefined;
    if (!device || source !== channelSource(device.channel)) return reject('unmapped source');
    if (!io.ready()) return false;
    const state = deviceStates.get(device.id);
    // The start-level handler or hot load initializes before processing traffic.
    if (!state) return false;

    const sample = parseSample(payload);
    if (!sample) return reject('invalid sample');
    const now = io.now();
    if (sample.sampleTime > now) return reject('future sample');
    if (sample.sampleTime <= state.watermark) return false;
    if (now - sample.sampleTime >= state.timeout) return reject('expired sample');

    state.watermark = state.sampleTime = sample.sampleTime;
    state.seen = now;
    state.deadline = sample.sampleTime + state.timeout;
    for (const [name, value] of Object.entries(sample.readings)) {
      const item = device.prefix + name;
      if (io.get(item) !== value) io.update(item, value);
    }
    io.update(device.prefix + 'SampleTime', io.formatTime(sample.sampleTime));
    io.update(device.prefix + 'LastSeen', io.formatTime(now));
    updateOnline(device, state);
    return true;
  }

  return {initialize, receive};
}

if (typeof Java !== 'undefined') {
  const {items, osgi, rules, triggers} = require('openhab');
  let started = false;
  const telemetry = createTelemetry({
    get: name => items.getItem(name).state,
    update: (name, value) => items.getItem(name).postUpdate(value),
    now: Date.now,
    ready: () => started,
    formatTime: ms => new Date(ms).toISOString(),
    schedule: (callback, delay) => setTimeout(callback, delay),
    cancel: timer => clearTimeout(timer),
    warn: message => console.warn(message),
  });

  rules.JSRule({
    id: 'techo_numbered_environment',
    name: 'Numbered T-Echo environmental telemetry',
    triggers: Object.entries(DEVICES).map(([name, device]) => triggers.GenericEventTrigger(
      'openhab/items/' + name + '/state', channelSource(device.channel), 'ItemStateEvent', device.id,
    )),
    execute: event => telemetry.receive(...originalUpdate(event, DEVICES)),
  });
  rules.JSRule({
    id: 'techo_numbered_startup',
    name: 'Restore numbered T-Echo freshness',
    triggers: [triggers.SystemStartlevelTrigger(100)],
    execute: () => {
      started = true;
      telemetry.initialize();
    },
  });

  const startup = osgi.getService('org.openhab.core.service.StartLevelService');
  if (startup?.getStartLevel() >= 100) {
    started = true;
    telemetry.initialize();
  }
}

if (typeof module !== 'undefined') module.exports = {parseSample, createTelemetry, originalUpdate};
