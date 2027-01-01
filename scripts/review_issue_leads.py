"""Historical typed measurements linked to one confirmed baseline, without intervention labels."""
import argparse
import os
from datetime import timedelta
from pathlib import Path

from household.codec import canonical, identity
from household.decision_comparison import _target, AIR, DEMAND, CHARGE
from household.decision_outcomes import scored_values
from household.state_confirmation import read_confirmed_state
from household.state_fields import clock
from household.state_outcome_store import read_archived_owner_score, read_checkpoint

HOURS = (1, 6, 12, 24)


def project(bundle, confirmed, *, lead):
    if (type(lead) is not int or lead not in HOURS or bundle['scenario_id'] != 'baseline'
            or not clock(bundle['origin']) <= clock(confirmed) < clock(bundle['valid_until'])):
        raise ValueError('confirmed baseline before target and expiry required')
    zero = clock(bundle['origin'])
    end = zero + timedelta(hours=lead)
    start = end - timedelta(hours=1)
    if clock(confirmed) >= end:
        raise ValueError('target not prospective at confirmation')
    scope = dict(air=AIR, ac=DEMAND, soc=CHARGE)
    products = {k: _target(bundle, v, start, end, clock(confirmed)) for k, v in scope.items()}
    keep = ('origin','bundle_id','input_snapshot_id','scenario_id')
    return dict({k:bundle[k] for k in keep}, start=start.isoformat(), end=end.isoformat(),
                products=products, values={k:p['value'] if p else None for k,p in products.items()})


def review(store, key, later, folders, guard):
    marker, original = read_confirmed_state(store, key, guard=guard)
    confirmation, update = read_confirmed_state(store, later, guard=guard)
    history = update['history']
    checkpoint, refs = read_checkpoint(store, history['outcome_watermark'], count=history['outcome_count'],
                                       known_at=update['published_at'], guard=guard)
    when = checkpoint['captured_at']
    if clock(when) < clock(marker['confirmed_at']):
        raise ValueError('not a later score checkpoint')
    refs = [r for r in refs if r['state_id'] == key]
    if len(refs) > len(HOURS)+1:
        raise ValueError('ambiguous references')
    scores = [(r, read_archived_owner_score(store, folders[r['owner']], r, guard=guard)) for r in refs]
    results = []
    for h in HOURS:
        hold = project(original['forecast'], marker['confirmed_at'], lead=h)
        selected = [pair for pair in scores if pair[0]['horizon_hours'] in (None, h)]
        known = scored_values(hold, selected, state_id=key, confirmed_at=marker['confirmed_at'], lead=h)
        values = {}
        for k, v in hold['values'].items():
            r = known.get(k)
            if r is not None and not clock(hold['end']) <= clock(r['available_at']) <= clock(when):
                raise ValueError('misdated score')
            status = 'pending' if clock(when) < clock(hold['end']) else 'no_qualified_score'
            if v is None:
                status = 'unsupported'
            elif r is not None:
                status = 'partial' if k == 'ac' and r['coverage_s'] != 3600 else 'measured'
            actual = r['value'] if status == 'measured' else None
            values[k] = dict(forecast=v, status=status, actual=actual, known=r,
                             forecast_minus_actual=None if actual is None else v - actual)
        results.append(dict(lead=h, start=hold['start'], end=hold['end'], values=values))
    return dict(schema='household-baseline-outcomes/v1', issue=key, bundle=original['forecast']['bundle_id'],
                confirmed_at=marker['confirmed_at'], as_of=when, assessment=later,
                confirmed_assessment=confirmation['confirmation_id'], watermark=history['outcome_watermark'],
                rows=results, alternative_outcome=None, automatic_actuation=False, training_allowed=False)


if __name__ == '__main__':
    from household_cycle_pressure import PublicationHeadroom
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('store', type=Path)
    p.add_argument('state')
    p.add_argument('later')
    p.add_argument('thermal', type=Path)
    p.add_argument('energy', type=Path)
    a = p.parse_args()
    paths = dict(shared_thermal=a.thermal, shared_energy=a.energy)
    if not all(os.statvfs(port).f_flag & os.ST_RDONLY for port in (a.store, *paths.values())):
        raise ValueError('mount original stores read-only')
    result = review(a.store, a.state, a.later, paths, PublicationHeadroom().check)
    raw = canonical(dict(result, review_id=identity(result)))
    if len(raw) > 16384:
        raise ValueError('outcome proof too large')
    print(raw.decode())
