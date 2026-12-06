import { isCorrelatedControl } from './catalog.js';
import { CURRENT_RELEASE_MODE, isDirectControlAllowed, resolveReleaseMode } from '../releaseMode.js';

export const CONTROL_PHASES = Object.freeze([
  'confirmed',
  'unavailable',
  'holding',
  'pending',
  'accepted',
  'error',
  'unknown',
]);

// Live-verification gate for the correlated owner request channels. Every id is
// Flipped true 2026-07-19 after the attended Task 6 deployment: all three
// owner rules live with closed, receipt-bound transactions (greywater
// hex_southoutlet_cycle replace, night-load hex_night_load_override create,
// feeder 88bd9ec4de canonical replace). Controls.svelte threads this straight
// through to each Toggle.
export const VERIFIED_CAPABILITIES = Object.freeze({
  'feeder-request-v1': true,
  'greywater-request-v1': true,
  'night-load-owner-v1': true,
});

const INVALID_STATES = new Set(['', 'NULL', 'UNDEF']);

export function binaryValue(value) {
  if (value === undefined || value === null) return null;
  const normalized = String(value).trim().toUpperCase();
  if (INVALID_STATES.has(normalized)) return null;
  return normalized === 'ON' || normalized === 'OFF' ? normalized : null;
}

function providerAvailability(raw) {
  const statusInfo = raw?.statusInfo ?? raw;
  const status = typeof statusInfo?.status === 'string'
    ? statusInfo.status.trim().toUpperCase()
    : null;
  const statusDetail = typeof statusInfo?.statusDetail === 'string'
    ? statusInfo.statusDetail.trim()
    : '';
  const description = typeof statusInfo?.description === 'string'
    ? statusInfo.description.trim()
    : '';
  const detail = description || (statusDetail !== 'NONE' ? statusDetail : '');

  if (!status) {
    return { online: false, reason: 'Provider Thing status unavailable — read-only', detail: '' };
  }
  if (status !== 'ONLINE') {
    return { online: false, reason: `Provider ${status} — read-only`, detail };
  }
  return { online: true, reason: '', detail: '' };
}

function unavailable(reason, detail = '') {
  return {
    phase: 'unavailable',
    enabled: false,
    value: null,
    valueLabel: 'Unavailable',
    reason,
    detail,
  };
}

function circadianCheckedAt(raw) {
  const receipt = String(raw ?? '').match(/\bcheckedAt=([^\s]+)/);
  return receipt ? Date.parse(receipt[1]) : null;
}

export function circadianHealthEvaluationAt(raw, nowMs) {
  const checkedAt = circadianCheckedAt(raw);
  if (!Number.isFinite(checkedAt)) return null;
  if (checkedAt > nowMs) return checkedAt;
  const deadline = checkedAt + 10 * 60000 + 1;
  return deadline > nowMs ? deadline : null;
}

function circadianHealth(raw, nowMs = Date.now()) {
  if (raw === undefined || raw === null || INVALID_STATES.has(String(raw).trim().toUpperCase())) {
    return { healthLabel: 'Health unavailable', detail: 'No circadian result reported' };
  }
  const detail = String(raw);
  const checkedAt = circadianCheckedAt(detail);
  const receipt = checkedAt !== null;
  if (receipt) {
    const age = nowMs - checkedAt;
    if (!Number.isFinite(age) || age < 0 || age > 10 * 60_000) {
      return { healthLabel: 'Health unavailable', detail: `Circadian result is stale. ${detail}` };
    }
  }
  if (/^disabled$/i.test(detail.trim())) return { healthLabel: 'Disabled', detail };
  if (/^unavailable\b/i.test(detail)) return { healthLabel: 'Health unavailable', detail };
  // OFF is normal. Legacy CLI exceptions/unknown states were missed by the old
  // blanket 'skip' matcher; retain their interpretation during rule rollback.
  const degraded = /(backoff|degrad|fail|error|offline|unavailable|(?:state|temp)-exc|state-unknown)/i.test(detail);
  return { healthLabel: degraded ? 'Degraded' : receipt ? 'Healthy' : 'Health unavailable', detail };
}

function couplingDetail(value) {
  const state = binaryValue(value);
  return state ? `Feeder policy override ${state}` : 'Feeder policy override unavailable';
}

function enabledState(value, extras = {}) {
  return {
    phase: 'confirmed',
    enabled: true,
    value,
    valueLabel: value,
    reason: '',
    detail: '',
    ...extras,
  };
}

function disabledStatus(value, reason, extras = {}) {
  return {
    phase: 'confirmed',
    enabled: false,
    value,
    valueLabel: value,
    reason,
    detail: '',
    ...extras,
  };
}

export function deriveControlState(control, context = {}) {
  const {
    items = {},
    connection = 'connecting',
    releaseMode = CURRENT_RELEASE_MODE,
    providerOnline = {},
    capabilities = {},
    ownerTransitioning = false,
    ownerBusy = false,
  } = context;

  if (!control) return unavailable('Control unavailable');
  if (connection !== 'live') return unavailable('openHAB unavailable');

  const value = binaryValue(items[control.stateItem]);
  if (control.kind === 'binary') {
    const provider = providerAvailability(providerOnline[control.stateItem]);
    if (!provider.online) {
      return unavailable(provider.reason, provider.detail);
    }
    if (!value) return unavailable('State unavailable');
    if (!isDirectControlAllowed(control, releaseMode)) {
      return disabledStatus(value, 'Maintenance release — commands unavailable');
    }
    return enabledState(value);
  }

  if (!value) return unavailable('State unavailable');
  if (isCorrelatedControl(control) && !['safe-compat', 'full'].includes(resolveReleaseMode(releaseMode))) {
    return disabledStatus(value, 'Maintenance release — commands unavailable');
  }

  if (control.kind === 'binary-policy') {
    const status = control.healthItem
      ? circadianHealth(items[control.healthItem], context.nowMs)
      : { detail: control.stateDetails?.[value] ?? '' };
    if (!isDirectControlAllowed(control, releaseMode)) {
      return disabledStatus(value, 'Maintenance release — commands unavailable', status);
    }
    return enabledState(value, status);
  }

  if (control.kind === 'owned-binary') {
    const detail = control.couplingItem ? couplingDetail(items[control.couplingItem]) : '';
    const override = binaryValue(items.OverrideSwitch);

    // Override-independent loads (goat cam) are not owned by the night-load
    // override, so OverrideSwitch state neither locks nor gates them. The
    // transient owner-serialization gates below still apply.
    if (!control.overrideIndependent) {
      if (override === 'ON') {
        return disabledStatus(value, 'Owned by Night Load Override', { detail });
      }
      if (!override) {
        return disabledStatus(value, 'Override status unavailable — read-only', { detail });
      }
    }
    if (ownerTransitioning) {
      return disabledStatus(value, 'Night Load Override transition in progress', { detail });
    }
    if (ownerBusy) {
      return disabledStatus(value, 'Night Load Override owner busy', { detail });
    }
    if (capabilities[control.capability] !== true) {
      return disabledStatus(value, 'Owner request channel unavailable — status only', { detail });
    }
    const provider = providerAvailability(providerOnline[control.stateItem]);
    if (!provider.online) {
      return unavailable(provider.reason, provider.detail || detail);
    }
    return enabledState(value, { detail });
  }

  if (control.kind === 'action') {
    if (capabilities[control.capability] !== true) {
      return disabledStatus(value, 'Feeder request channel unavailable — actuator status only');
    }
    // Physical loads keep their provider gates.
    const provider = providerAvailability(providerOnline[control.stateItem]);
    if (!provider.online) return unavailable(provider.reason, provider.detail);
    return enabledState(value);
  }

  if (control.kind === 'safety-request') {
    if (capabilities[control.capability] !== true) {
      return disabledStatus(value, 'Circulation request channel unavailable — actuator status only');
    }
    // Physical loads keep their provider gates.
    const provider = providerAvailability(providerOnline[control.stateItem]);
    if (!provider.online) return unavailable(provider.reason, provider.detail);
    return enabledState(value);
  }

  if (control.kind === 'policy-status') {
    if (capabilities[control.capability] !== true) {
      return disabledStatus(value, 'Owner request channel unavailable — status only');
    }
    // OverrideSwitch is a logical policy switch — it has no provider Thing and
    // is never gated on provider health. During its own transition it serializes.
    if (ownerTransitioning) {
      return disabledStatus(value, 'Night Load Override transition in progress');
    }
    if (ownerBusy) {
      return disabledStatus(value, 'Night Load Override owner busy');
    }
    return enabledState(value);
  }

  return unavailable('Control kind unavailable');
}

const OUTCOME_PRESENTATIONS = Object.freeze({
  confirmed: { label: 'Confirmed', tone: 'success' },
  unavailable: { label: 'Unavailable', tone: 'muted' },
  holding: { label: 'Hold…', tone: 'active' },
  pending: { label: 'Sending…', tone: 'active' },
  accepted: { label: 'Accepted', tone: 'success' },
  error: { label: 'Failed', tone: 'error' },
  unknown: { label: 'Outcome unknown', tone: 'warning' },
});

export function outcomePresentation(phase) {
  return OUTCOME_PRESENTATIONS[phase] ?? OUTCOME_PRESENTATIONS.unknown;
}
