import { writable } from 'svelte/store';
import { closeModal } from '../ui/closeModal.js';

let nextOpenId = 0;

export const weatherDetailStore = writable({
  open: false,
  openId: 0,
  date: null,
  detailScope: null,
  label: '',
  openedAtMs: 0,
  opener: null,
});

export function openWeatherDetail({ date = null, label = 'Forecast', detailScope = null } = {}) {
  weatherDetailStore.set({
    open: true,
    openId: ++nextOpenId,
    date,
    detailScope,
    label,
    openedAtMs: Date.now(),
    opener: typeof document !== 'undefined' && document.activeElement instanceof HTMLElement
      ? document.activeElement
      : null,
  });
}

export function closeWeatherDetail() {
  closeModal(weatherDetailStore);
}
