import { tick } from 'svelte';
import { get } from 'svelte/store';

// Keep the opener only until the closing DOM update completes. A later modal
// opening must never have its focus stolen by an earlier close callback.
export function closeModal(store, cleared = {}) {
  let opener = null, openId = null;
  store.update(state => {
    if (state.open) { opener = state.opener; openId = state.openId; }
    return { ...state, ...cleared, open: false, opener: null };
  });
  if (!opener) return;
  void tick().then(() => {
    const state = get(store);
    if (!state.open && state.openId === openId && opener.isConnected) opener.focus?.();
  });
}
