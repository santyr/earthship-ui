"""Test lag at constant total capacity on the frozen December observation grid.

This is a structural sensitivity under observed weather. Reproduce every
original two-node score before attributing a difference to slower heat release.
"""
import argparse
from dataclasses import asdict
from pathlib import Path
from statistics import fmean
from time import monotonic

from heat_residual import walk_forward
from household.codec import canonical, identity, loads
from household.state_fields import clock
from review_heat_path import ARMS, summarize
from review_heat_response import CONTRASTS, DAY, hourly, observations, scoring
from review_heat_transfer import DAYS, FIRST, inputs, reopen, specification_at_review
from review_thermal_inputs import check, read
from thermal_model.heat_balance import Forcing, instant
from thermal_model.heat_identification import HOUR
from thermal_model.slow_mass import Reservoir


SPLIT = Reservoir(fraction=.5, relaxation_hours=24.)
LAST = FIRST + len(DAYS) * DAY


def traces(rows, name, model, guard):
    """Both paths use only the starting observation and the same forcing."""
    check(name in ARMS and 1 <= len(rows) <= 72, 'unknown or oversized thermal contrast')
    first = rows[0].sample
    op = model.operator
    before = after = op.inverse(first.air, first.wall)
    measured = [[first.air, first.wall]]
    old, new = measured.copy(), measured.copy()
    for i, row in enumerate(rows):
        if i % 12 == 0:
            guard()
        x = CONTRASTS[name].convert(row)
        t = instant(x.start)
        check(t == instant(first.start) + i * HOUR and measured[-1] == [x.air, x.wall],
              'nonconsecutive hourly evidence')
        before = model.simulate(before, x).state
        forcing = Forcing(t, t+HOUR, x.outdoor, x.boundary, x.heat, model.assumed_internal_kw)
        after = SPLIT.advance(model.plant, after, forcing).state
        measured.append([x.end_air, x.end_wall])
        old.append([before.air, op.predicted(before)])
        new.append([after.air, op.predicted(after)])
    return measured, old, new


def window(hours, gaps, start, limit=LAST):
    """Truncate on the first evidence break, including a censored last day."""
    steps = []
    for i in range(72):
        t = start + i * HOUR
        if t >= limit:
            return steps, 'outside_study'
        if t not in hours:
            return steps, gaps.get(t, 'outside_grid')
        steps.append(hours[t])
    return steps, None


def review_day(date, baseline, models, hours, gaps, guard):
    t = FIRST + DAYS.index(date) * DAY
    steps, stop = window(hours, gaps, t)
    n = len(steps)
    check(baseline['date'] == date and clock(baseline['origin']) == t and
          baseline['consecutive_hours'] == min(n, 24), 'original day support differs')
    result = dict(date=date, origin=t, hours=n, arms={}, stopped_by=stop,
                  first_day_known=max(r.sample.available_at for r in steps[:24]) if n >= 24 else None)
    if n == 0:
        return result
    for arm in ARMS:
        reference = models[arm][0]
        observed, old, new = traces(steps, arm, reference, guard)
        oracle = baseline['errors']
        for key, series in [('observation', observed), (arm, old), (arm+'.slow', new)]:
            metrics = scoring(series, observed, t)
            if key in oracle:
                original = scoring(series[:25], observed[:25], t)
                check(canonical(original) == canonical(oracle[key]), 'changed frozen two-node result')
            else:
                check(key == arm+'.slow', 'missing control series')
            cooling = {}
            for h in (24, 48, 72):
                if n >= h:
                    # Signed error of the 6 PM to 6 AM change. No observed
                    # temperature is used to reset either response.
                    cooling[str(h)] = 1.8 * ((series[h][0] - series[h-12][0]) -
                                             (observed[h][0] - observed[h-12][0]))
            result['arms'][key] = dict(**metrics, cooling_f=cooling)
    return result


def report(rows, name):
    out = summarize(rows, name)
    for h in (24, 48, 72):
        required = rows[::h//24]
        values = [v['arms'][name] for v in required if v['hours'] >= h]
        pair = [x['lead_error_f'][str(h)] for x in values]
        cooling = [x['cooling_f'][str(h)] for x in values]
        out['endpoint'][str(h)] = dict(
            scheduled=len(required), count=len(pair),
            missing={v['date']:v['stopped_by'] for v in required if v['hours'] < h},
            mae_f=[fmean(abs(y) for y in side) for side in zip(*pair)] if pair else None,
            signed_range_f=[[min(side), max(side)] for side in zip(*pair)] if pair else None,
            cooling_mae_f=fmean(map(abs, cooling)) if cooling else None)
    return out


def review(held, frozen, parent, witness, witness_id, glass, guard):
    models = reopen(frozen, glass, parent)
    info, parts, pins = held
    check(witness['schema'] == 'earthship-conditional-heat-transfer/v1' and
          witness['transfer_id'] == witness_id == identity({k:v for k,v in witness.items() if k != 'transfer_id'})
          and witness['fit'] == parent and witness['inputs'] == pins and witness['dataset'] == info['dataset']
          and witness['measured_conditioning'] is True and
          all(witness[k] is False for k in ('issued','selection_allowed','automatic_actuation','qualified'))
          and all(b['epochs'] == frozen['epochs'] and b['site'] == frozen['site'] for b in parts),
          'wrong fixed response, baseline, site or epoch')
    table = observations(parts, info, guard)
    hours, gaps = hourly({t:r for t,r in table.items() if t >= FIRST}, glass, guard, separate=True)
    rows = [review_day(d, old, models, hours, gaps, guard)
            for d,old in zip(DAYS, witness['rows'], strict=True)]
    metrics, changes = {}, {}
    for arm in ARMS:
        alt = arm+'.slow'
        for name in (arm, alt):
            metrics[name] = report(rows, name)
        changes[arm] = {r['date']: [y-x for x,y in zip(
            r['arms'][arm]['first_day']['mae'], r['arms'][alt]['first_day']['mae'], strict=True)]
            for r in rows if r['hours'] >= 24}
    lineage = identity(dict(parent=parent, site=frozen['site'], epochs=frozen['epochs'],
                            forcing='observed', response='glass', observations=['air','wall']))
    bias = walk_forward(rows, lineage=lineage, first_holdout=FIRST, guard=guard)
    return dict(bias=bias, schema='earthship-slow-reservoir-study/v1', parent=parent, control=witness_id,
                sensitivity=asdict(SPLIT), rows=rows, metrics=metrics, paired_mae_delta_f=changes,
                scheduled=len(rows), observed_weather=True, capacity_identified=False, issued=False,
                qualified=False, selection_allowed=False, automatic_actuation=False)


def main():
    from household_cycle import CycleGuard
    from household_cycle_pressure import PublicationHeadroom
    args = argparse.ArgumentParser(description=__doc__)
    for key in ('fit', 'control'):
        args.add_argument(key, type=Path)
        args.add_argument(key+'_id')
    args.add_argument('summary', type=Path)
    args.add_argument('segments', type=Path, nargs='+')
    a = args.parse_args()
    guard = CycleGuard(PublicationHeadroom().check, deadline=monotonic()+16)
    guard()
    result = review(inputs(a.summary, a.segments, guard), loads(read(a.fit, 65536)), a.fit_id,
                    loads(read(a.control, 2 << 20)), a.control_id, specification_at_review(), guard)
    data = canonical(dict(result=result, digest=identity(result)))
    check(len(data) <= 1 << 20, 'oversized heat diagnostic')
    guard()
    print(data.decode())


if __name__ == '__main__':
    main()
