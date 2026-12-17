export const CONTROL_OUTCOME_TTL_MS = 15 * 60_000;

const PHASE_ALIASES = Object.freeze({
  error: 'failed',
  unknown: 'outcome-unknown',
  accepted: 'sent-unconfirmed',
});

export function normalizeControlOutcome(record, now = Date.now) {
  const controlId = String(record?.controlId ?? '').trim();
  if (!controlId) throw new TypeError('control outcome requires controlId');
  const rawPhase = String(record?.phase ?? '').trim().toLowerCase();
  const phase = PHASE_ALIASES[rawPhase] ?? rawPhase;
  const transitionAt = Number.isFinite(Number(record?.transitionAt))
    ? Number(record.transitionAt)
    : now();
  return {
    ...record,
    controlId,
    controlLabel: String(record?.controlLabel ?? controlId),
    phase,
    reason: String(record?.reason ?? ''),
    transitionAt,
  };
}

