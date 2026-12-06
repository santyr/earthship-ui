import { writable } from 'svelte/store';

import { CONTROL_OUTCOME_TTL_MS, normalizeControlOutcome as normalize } from './outcomeProtocol.js';
export { CONTROL_OUTCOME_TTL_MS } from './outcomeProtocol.js';

export function createOutcomeStore({
  now = Date.now,
  setTimer = setTimeout,
  clearTimer = clearTimeout,
} = {}) {
  const { subscribe, set } = writable([]);
  const records = new Map();
  let expiryTimer = null;

  function publish() {
    set([...records.values()].sort((a, b) => (
      a.transitionAt - b.transitionAt || a.controlId.localeCompare(b.controlId)
    )));
  }

  function expireAndSchedule() {
    if (expiryTimer !== null) {
      clearTimer(expiryTimer);
      expiryTimer = null;
    }
    const current = now();
    for (const [controlId, record] of records) {
      if (record.transitionAt + CONTROL_OUTCOME_TTL_MS <= current) records.delete(controlId);
    }
    publish();
    const nextExpiry = Math.min(
      Infinity,
      ...[...records.values()].map((record) => record.transitionAt + CONTROL_OUTCOME_TTL_MS),
    );
    if (Number.isFinite(nextExpiry)) {
      expiryTimer = setTimer(expireAndSchedule, Math.max(0, nextExpiry - current));
    }
  }

  return {
    subscribe,
    record(record) {
      const normalized = normalize(record, now);
      const current = records.get(normalized.controlId);
      if (!current || normalized.transitionAt >= current.transitionAt) {
        records.set(normalized.controlId, normalized);
      }
      expireAndSchedule();
      return normalized;
    },
    clear(controlId) {
      records.delete(String(controlId));
      expireAndSchedule();
    },
    reset() {
      records.clear();
      expireAndSchedule();
    },
    destroy() {
      if (expiryTimer !== null) clearTimer(expiryTimer);
      expiryTimer = null;
      records.clear();
      publish();
    },
  };
}

export const controlOutcomes = createOutcomeStore();

export function recordControlOutcome(record) {
  return controlOutcomes.record(record);
}
