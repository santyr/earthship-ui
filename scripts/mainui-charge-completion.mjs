// Pure, bounded presentation repair for the two identified legacy consumers.
// No transport, Item writes or equipment-control interface.
const TARGETS = new Set(['page_a7cb064d99', 'battery-metrics-vertical']);

export function buildUnknownCompletionView(original) {
  if (!original || !TARGETS.has(original.uid) || JSON.stringify(original).length > 65536) {
    throw new Error('Bounded identified MainUI component required');
  }
  const component = structuredClone(original);
  let changed = 0;
  function visit(node) {
    if (!node || typeof node !== 'object') return;
    const config = node.config;
    if (config?.title === 'Time to Full') {
      const key = typeof config.label === 'string' ? 'label' : 'after';
      const expression = config[key];
      const marker = ' : (((items.BMS_SOC.state';
      const offset = typeof expression === 'string' ? expression.lastIndexOf(marker) : -1;
      if (offset < 0 || !expression.includes('BMS_TimeToFull_Smoothed') ||
          !expression.slice(offset).includes("? 'Full' :")) {
        throw new Error('Expected ambiguous completion branch required');
      }
      config[key] = expression.slice(0, offset) + " : 'Completion unknown'";
      if (typeof config.iconColor === 'string' && config.iconColor.includes('BMS_SOC')) {
        config.iconColor = 'gray';
      }
      if (typeof config.style?.['--f7-list-item-after-color'] === 'string' &&
          config.style['--f7-list-item-after-color'].includes('BMS_SOC')) {
        config.style['--f7-list-item-after-color'] = '#AAAAAA';
      }
      changed += 1;
    }
    for (const [key, value] of Object.entries(node)) {
      if (key === 'config') continue;
      if (Array.isArray(value)) value.forEach(visit);
      else if (value && typeof value === 'object') visit(value);
    }
  }
  visit(component);
  if (changed !== 1) throw new Error('Exactly one identified completion display required');
  return { component, changed };
}
