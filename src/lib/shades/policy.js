// Presentation of backend evaluations only. This module cannot authorize,
// schedule or dispatch movement, and never derives policy from browser Items.
const ZONES = ['kitchen', 'living', 'bathroom', 'bedroom'];
const STATUSES = new Set(['automation_off', 'nightly_override', 'policy_unavailable', 'override_unavailable',
  'awaiting_commissioning', 'automation_not_released', 'eligible']);

export function validateShadePolicySnapshot(snapshot) {
  return snapshot?.schemaVersion === 1
    && Number.isSafeInteger(snapshot.generation) && snapshot.generation >= 0
    && typeof snapshot.sessionId === 'string' && snapshot.sessionId.length > 0
    && typeof snapshot.connected === 'boolean'
    && ZONES.every(zone => {
      const entry = snapshot.zones?.[zone];
      return entry && ['ON', 'OFF', null].includes(entry.saved)
        && typeof entry.authoritative === 'boolean' && STATUSES.has(entry.status)
        && typeof entry.label === 'string' && entry.label.length > 0 && entry.label.length <= 160;
    });
}

export function shadePolicyPresentation(snapshot, zone) {
  const valid = validateShadePolicySnapshot(snapshot) && ZONES.includes(zone);
  const entry = valid ? snapshot.zones[zone] : null;
  const confirmed = valid && snapshot.connected && entry.authoritative && entry.saved !== null;
  return {
    checked: confirmed ? entry.saved === 'ON' : 'mixed',
    savedLabel: confirmed ? `Saved ${entry.saved}` : 'Unknown',
    label: confirmed ? entry.label : 'Paused — policy unavailable',
    canSave: Boolean(confirmed),
  };
}

export { SHADE_POLICY_REQUEST_TIMEOUT_MS, createShadePolicyRequests } from './policyRequests.js';
