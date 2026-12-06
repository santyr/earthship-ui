import { writable } from 'svelte/store';
import { closeModal } from './closeModal.js';

// Explicit chart selection only. Item identities, numerical policies and all
// presentation labels are resolved by the household server's registered chart.
let nextOpenId = 0;
export const chartStore = writable({ open: false, openId: 0, chart: null, initialHours: 24, opener: null });
export function openChart({ chart, initialHours = 24 } = {}) {
  chartStore.set({ open: true, openId: ++nextOpenId, chart, initialHours,
    opener: typeof document !== 'undefined' && document.activeElement instanceof Element && typeof document.activeElement.focus === 'function' ? document.activeElement : null });
}
export function closeChart() { closeModal(chartStore, { chart: null }); }
