import { createHash } from 'node:crypto';

export const OVERVIEW_BATTERY_WRAPPER = '/static/household-shared-overview-battery.html';
const originalHash = 'ade3deb1f593c5a8cac365212112d40c6271198dbc2ecc334d6a89e28b00b9d2';
const dcCardHash = 'd55c3f2ead16f558befe9544ca1cc6aece1eec0126f376865f4cd2341a9df2a5';
const installedWidgetHash = 'ddb5daac62fc1622f85de67629c4942b3a6d5b463208c82d7a8844dfbdf0d313';

function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (!value || typeof value !== 'object') return value;
  return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
}

function hash(value) {
  return createHash('sha256').update(JSON.stringify(canonical(value))).digest('hex');
}

export function migrateOverviewBatteryPresentation(original) {
  if (original?.uid !== 'battery-metrics-vertical' || Buffer.byteLength(JSON.stringify(original)) > 65536) {
    throw Error('Identified bounded battery widget required');
  }
  const { timestamp, ...body } = original;
  if (hash(body) !== originalHash) {
    throw Error('Unrecognized battery widget layout or settings');
  }
  const component = structuredClone(original);
  const list = component.slots.default[0];
  for (const item of list.slots.default) {
    const { action, actionAnalyzerItems, title } = item.config;
    item.config = { action, actionAnalyzerItems, title: `${title} history` };
  }
  component.slots.default.unshift({ component: 'oh-webframe-card', config: {
    src: OVERVIEW_BATTERY_WRAPPER, height: 180, borders: false,
  } });
  return { component };
}

export function migrateOverviewBatteryDcPresentation(originalPage, installedWidget) {
  if (originalPage?.uid !== 'overview' || installedWidget?.uid !== 'battery-metrics-vertical' ||
    [originalPage, installedWidget].some(resource => Buffer.byteLength(JSON.stringify(resource)) > 65536)) {
    throw Error('Identified bounded Overview page and battery widget required');
  }
  const { timestamp, ...body } = installedWidget;
  if (hash(body) !== installedWidgetHash) throw Error('Unrecognized installed battery widget');
  const page = structuredClone(originalPage);
  const rows = page.slots?.default?.[0]?.slots?.default;
  const cards = (rows ?? []).flatMap(row => row.slots?.default ?? []).flatMap(column => column.slots?.default ?? []);
  const matches = cards.filter(card => card.config?.actionPage === 'page:BatteryVoltage');
  if (matches.length !== 1 || hash(matches[0]) !== dcCardHash ||
    cards.filter(card => card.component === 'widget:battery-metrics-vertical').length !== 1) {
    throw Error('Unrecognized Overview battery placement');
  }
  const { action, actionPage, noBorder, noShadow } = matches[0].config;
  matches[0].config = { action, actionPage, title: 'Battery history', label: 'Open battery voltage chart',
    icon: 'iconify:mdi:battery', noBorder, noShadow };
  const widget = structuredClone(installedWidget);
  widget.slots.default[0].config.height = 250;
  return { page, widget };
}
