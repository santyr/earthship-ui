"""Orchestrate shadow records under the existing advice lock, quota and markers."""
from hashlib import sha256
from pathlib import Path

from . import decision_comparison as decision
from .codec import canonical, identity, loads
from .decision_comparison import site_fan
from .state_fields import clock


def runtime():
    # The original advice runtime owns policy, contracts and selection. These
    # additional adapters are needed only to reproduce the non-selectable rows.
    from household_snapshot import _read
    root = Path(__file__).resolve().parent
    return {f: sha256(_read(root / f, 262144)).hexdigest() for f in
            ('decision_originals.py', 'decision_comparison.py', 'scenarios.py', 'forecast_graph.py')}


def _evaluate(*, snapshot, forecast, policy, now, original, fan, guard):
    rows = decision.compare(snapshot=snapshot, bundle=forecast, policy=policy, now=now,
                            original=original, fan=fan, guard=guard)
    if rows:
        # The capsule's evidence_id covers the program and every frozen row.
        rows[0].pop('comparison_id')
        rows[0]['comparison_runtime'] = runtime()
        rows[0]['comparison_id'] = identity(rows[0])
    return rows


def prepare(*, snapshot, forecast, policy, context, now, original, previous, guard):
    """Build optional comparisons before committing either kind of update."""
    if forecast is None or context is None:
        return []
    from .state_advice_originals import MAX_BYTES
    # Leave room for the unchanged advice replay inputs and runtime manifest.
    used = len(canonical(dict(context=context, original=original,
                              previous=None if previous is None else previous['advisories'])))
    if used + decision.BOUND + 16384 > MAX_BYTES:
        return []
    guard()
    try:
        rows = _evaluate(snapshot=snapshot, forecast=forecast, policy=policy, now=now, original=original,
                         fan=site_fan(), guard=lambda: None)
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError):
        # Optional work has no right to withdraw the issued baseline. Failure
        # to produce this supplement is visible as no confirmed comparison.
        rows = []
    guard()
    return rows if len(canonical(dict(rows=rows))) <= decision.BOUND else []


def read_confirmed_comparison(store, state_id, *, guard):
    """Independent cold replay for audit, outcome validation and rollback."""
    from .state_advice_originals import read_confirmed_advice, MAX_BYTES
    from .state_confirmation import read_confirmed_state
    from .state_policy import replay_effective_advice_policy
    from .state_storage import read_private_file

    receipt, state = read_confirmed_state(store, state_id, guard=guard)
    if state['advisories'] is None:
        return None
    confirmation, report = read_confirmed_advice(store, state_id)
    guard()
    raw = read_private_file(Path(store) / 'advice-originals' / (state_id + '.json'), MAX_BYTES)[0]
    original = loads(raw)
    if (canonical(original) != raw or original['evidence_id'] != confirmation['evidence_id']
            or identity({k:v for k,v in original.items() if k != 'evidence_id'}) != original['evidence_id']
            or receipt['state_bytes_sha256'] != confirmation['state_bytes_sha256']):
        raise ValueError('confirmed advice custody differs')
    inputs = original['inputs']
    rows = inputs['candidate_scenarios']
    if not any(isinstance(x, dict) and x.get('schema') == decision.SCHEMA for x in rows):
        return None
    if len(rows) != 2 or rows[0].get('comparison_runtime') != runtime():
        raise ValueError('exact comparison runtime required')
    expected = _evaluate(snapshot=state['snapshot'], forecast=state['forecast'],
        policy=replay_effective_advice_policy(inputs['policy_context']), now=report['evaluated_at'],
        original=inputs.get('forecast_snapshot'), fan=rows[0]['assumptions'], guard=guard)
    if canonical(rows) != canonical(expected) or any(x['policy_id'] != report['policy_id'] for x in rows):
        raise ValueError('comparison replay differs')
    return dict(state_id=state_id, advisory_id=report['advisory_id'], confirmed_at=receipt['confirmed_at'],
                evidence_id=original['evidence_id'], scenarios=rows, automatic_actuation=False)


def review_endpoint(review, *, at, observations, delivered=None, response=None):
    """Compare only the original predictions with independently qualified facts.

    The caller supplies verified endpoint observations from the existing
    scorers. Unknown exposure or a changed routine limits attribution. There
    are no outcome labels for alternatives and no learning or selection here.
    """
    hold, child = review['scenarios']
    if (hold['status'] != 'hold' or child['parent_id'] != hold['parent_id']
            or child['end'] != hold['end'] or child['scenario_id'] == hold['scenario_id']
            or child['eligible'] is not False or review['automatic_actuation'] is not False):
        raise ValueError('one confirmed shadow parent required')
    if delivered is not None and (delivered['state_id'] != review['state_id'] or
            delivered['comparison_id'] != child['comparison_id'] or not
            clock(review['confirmed_at']) <= clock(delivered['at']) < clock(child['valid_until'])
            or clock(delivered['at']) > clock(at)):
        raise ValueError('delivery must match the original issue and clock')
    if response not in (None, 'routine_changed', 'routine_confirmed'):
        raise ValueError('unknown response')
    if set(observations) - set(hold['values']):
        raise ValueError('unknown measurement')
    results = {}
    for k, predicted in hold['values'].items():
        r = observations.get(k)
        status = 'pending' if clock(at) < clock(hold['end']) else 'missing'
        error = actual = source = None
        if predicted is None:
            status = 'forecast_unavailable'
        elif r is not None:
            if (r['end'] != hold['end'] or r['product_id'] != hold['products'][k]['product_id']
                    or r['unit'] != {'ac': 'kWh', 'soc': 'percent', 'air': 'degF'}[k]
                    or (k == 'ac' and r['start'] != hold['start'])
                    or not clock(hold['end']) <= clock(r['available_at']) <= clock(at)):
                raise ValueError('measurement scope, identity or maturity differs')
            if r['qualified'] is True and (k != 'ac' or r['coverage_s'] == 3600):
                from math import isfinite
                actual = r['value']
                if type(actual) not in (int, float) or not isfinite(actual):
                    raise ValueError('finite observation required')
                status = 'observed' if response == 'routine_confirmed' else 'exposure_unresolved'
                error = predicted - actual
                source = r['source_id']
            else:
                status = 'unqualified'
        results[k] = dict(status=status, forecast=predicted, actual=actual, error=error, source_id=source)
    return dict(state_id=review['state_id'], comparison_id=child['comparison_id'], end=hold['end'],
                hold=results, alternative_outcome=None, delivered=delivered, response=response,
                training_allowed=False, automatic_actuation=False)
