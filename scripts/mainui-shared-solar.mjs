// Bounded presentation migration; this module has no transport or Item authority.
const LEGACY = ['Predicted_PV_Today_kWh', 'Predicted_SoC_Trough_Tomorrow'];
export const SHARED_SUMMARY_WRAPPER = '/static/household-shared-forecast.html';
export function buildSharedSolarView(original, {summaryUrl = SHARED_SUMMARY_WRAPPER} = {}) {
  if (original?.uid !== 'page_a7cb064d99' || JSON.stringify(original).length > 65536) throw Error('Identified bounded Solar page required');
  if (summaryUrl !== SHARED_SUMMARY_WRAPPER) throw Error('Fixed same-host summary wrapper required');
  const component = structuredClone(original);
  let changed = 0;
  function visit(value) {
    if (!value || typeof value !== 'object') return;
    for (const child of Object.values(value)) {
      if (!Array.isArray(child)) { if (child && typeof child === 'object') visit(child); continue; }
      for (let i = 0; i < child.length; i++) {
        const row = child[i], cols = row?.component === 'oh-grid-row' ? row.slots?.default : null;
        if (Array.isArray(cols)) {
          const targets = cols.filter(col => col?.slots?.default?.some(card => LEGACY.includes(card.config?.item)));
          if (targets.length) {
            if (targets.length !== 2 || targets.some(col => col.component !== 'oh-grid-col' || col.slots.default.length !== 1 || col.slots.default[0].component !== 'oh-label-card') || new Set(targets.map(col => col.slots.default[0].config.item)).size !== 2) throw Error('Expected two forecast-only columns required');
            row.slots.default = cols.filter(col => !targets.includes(col));
            child.splice(i + 1, 0, {component: 'oh-grid-row', config: {}, slots: {default: [
              {component: 'oh-grid-col', config: {}, slots: {default: [
                {component: 'oh-webframe-card', config: {title: 'Shared forecast', src: summaryUrl, height: 390, borders: false}},
              ]}},
            ]}});
            changed++; i++;
          }
        }
        visit(row);
      }
    }
  }
  visit(component);
  if (changed !== 1) throw Error('Exactly one legacy forecast row required');
  const text = JSON.stringify(component);
  if ([...LEGACY, 'Forecast_PV_Error_7d', 'Forecast_Trough_Error_7d'].some(item => text.includes(item))) throw Error('Unmigrated legacy forecast reference remains');
  return {component, replacedForecasts: LEGACY, sharedFrames: 1};
}
