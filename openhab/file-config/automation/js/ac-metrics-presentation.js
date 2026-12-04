const { items, rules, triggers } = require('openhab');

const displayItem = 'AC_Metrics_Display';
const readings = [
  { item: 'ConextGateway_ACPowerValue', unit: 'W', pattern: '%d %unit%' },
  { item: 'ConextGateway_ACTotalCurrentValue', unit: 'A', pattern: '%.2f %unit%' },
];
const maxAgeMs = 30000;
const quantity = /^([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?)\s+([WA])$/i;

function label({ item: name, unit, pattern }, now) {
  try {
    const item = items.getItem(name);
    const stamp = item.lastStateUpdateInstant;
    const updatedAt = stamp == null ? NaN : Number(stamp.toEpochMilli());
    if (!Number.isSafeInteger(updatedAt) || updatedAt <= 0 || updatedAt > now || now - updatedAt >= maxAgeMs) return '—';
    const state = String(item.state).trim();
    const match = state.length <= 128 ? quantity.exec(state) : null;
    if (!match || match[2] !== unit || !Number.isFinite(Number(match[1]))) return '—';
    // Use the same OpenHAB QuantityType formatter as the original displayState.
    const formatted = item.rawState?.format(pattern);
    return formatted == null ? state : String(formatted);
  } catch (_) {
    return '—';
  }
}

rules.JSRule({
  id: 'ac_metrics_display',
  name: 'Inverter AC metrics display',
  triggers: [
    ...readings.map(({ item }) => triggers.ItemStateUpdateTrigger(item)),
    triggers.GenericCronTrigger('0/5 * * * * ?'),
  ],
  execute: () => {
    const now = Date.now();
    const value = readings.map(source => label(source, now)).join(' | ');
    const display = items.getItem(displayItem);
    if (String(display.state) !== value) display.postUpdate(value);
  },
});
