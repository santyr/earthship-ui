"""Offline decision trace on a read-only archive. No latest lookup or publication."""
from pathlib import Path
import argparse
import os

from household.codec import canonical, identity
from household.state_fields import clock
from household.decision_originals import read_confirmed_comparison, prepare
from household.decision_outcomes import later_review
from household.state_confirmation import read_confirmed_state
from household.state_policy import replay_effective_advice_policy
from household.state_advice_originals import read_confirmed_advice, read_advice_original


def trace_issue(store, state_id, *, guard, reconstruct=False):
    """Old, confirmed advice can be studied. It cannot acquire new originals."""
    confirmed = read_confirmed_comparison(store, state_id, guard=guard)
    if confirmed is not None:
        return dict(confirmed, reconstructed=False)
    if not reconstruct:
        raise ValueError('no confirmed comparison')
    marker, state = read_confirmed_state(store, state_id, guard=guard)
    advice_confirmation, report = read_confirmed_advice(store, state_id)
    value, verified = read_advice_original(store, state_id)
    inputs = value['inputs']
    if (report != verified or verified != state['advisories'] or inputs['candidate_scenarios']
            or value['evidence_id'] != advice_confirmation['evidence_id']
            or clock(marker['confirmed_at']) >= clock(report['valid_until'])):
        raise ValueError('expected a confirmed, unchanged baseline')
    context = inputs['policy_context']
    policy = replay_effective_advice_policy(context)
    rows = prepare(snapshot=state['snapshot'], forecast=state['forecast'], policy=policy, context=context,
                   now=report['evaluated_at'], original=inputs.get('forecast_snapshot'), previous=None, guard=guard)
    if len(rows) != 2 or rows[0]['policy_id'] != report['policy_id'] or rows[1]['status'] != 'withheld':
        raise ValueError('expected refusal under the original policy and evidence')
    return dict(state_id=state_id, advisory_id=report['advisory_id'], confirmed_at=marker['confirmed_at'],
                evidence_id=value['evidence_id'], scenarios=rows, automatic_actuation=False, reconstructed=True)


def main():
    from household_cycle_pressure import PublicationHeadroom
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('store', type=Path)
    parser.add_argument('state_id')
    parser.add_argument('--reconstruct', action='store_true')
    parser.add_argument('--later-state')
    parser.add_argument('--thermal', type=Path)
    parser.add_argument('--energy', type=Path)
    args = parser.parse_args()
    paths = {'shared_thermal':args.thermal, 'shared_energy':args.energy}
    folders = list(paths.values()) if args.later_state else []
    if not all(path and os.statvfs(path).f_flag & os.ST_RDONLY for path in [args.store, *folders]):
        raise ValueError('read-only original mounts required')
    guard = PublicationHeadroom().check
    trace = trace_issue(args.store, args.state_id, guard=guard, reconstruct=args.reconstruct)
    report = dict(decision=trace, trace_id=identity(trace), outcome=None, issued_comparison=not trace['reconstructed'],
                  automatic_actuation=False, training_allowed=False)
    if args.later_state:
        report['outcome'] = later_review(args.store, paths, decision=trace, later_state_id=args.later_state, guard=guard)
    raw = canonical(report)
    if len(raw) > 16384:
        raise ValueError('bounded review required')
    print(raw.decode())


if __name__ == '__main__':
    main()
