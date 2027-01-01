"""Offline test of two solar response estimators on the same heat balance.

With loss rates fixed, the room response is affine in the solar gains to
air and mass. Simulate zero, all-to-air and all-to-mass once per training
day. Fit the two differences jointly to complete observed trajectories.
No extra weather request, live configuration, or production model selection.
"""
import argparse
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from math import fsum, isfinite
from pathlib import Path
from statistics import fmean
from time import monotonic

from household.codec import canonical, identity, loads
from household.state_fields import clock
from review_heat_response import (CONTRASTS, hourly, observations, readings, requirements,
                                  scoring)
from review_heat_transfer import DAYS, FIRST, inputs, reopen, specification_at_review
from review_thermal_inputs import check, read
from thermal_model.heat_balance import LEADS, Plant, instant
from thermal_model.heat_identification import Estimate, HOUR, ZONE, _fit
from thermal_model.offline_training import require_fitting_optin

ARMS = ('glass', 'horizontal', 'wall_mixed')
METHOD = 'earthship-daily-sun-response/v1'
DAY = timedelta(days=1)


def _trajectory(model, samples, dark):
    """Only the first indoor observation initializes the state."""
    first = samples[0]
    state = model.operator.inverse(first.air, first.wall)
    path = []
    for sample in samples:
        forcing = replace(sample, heat=0.) if dark else sample
        state = model.simulate(state, forcing).state
        path.extend((state.air, model.operator.predicted(state)))
    return path


def complete_days(samples, start, stop, cutoff):
    """Require contiguous elapsed time. A change of clock offset cannot repeat an hour."""
    left, right, known = map(instant, (start, stop, cutoff))
    check(42*DAY <= right-left <= 70*DAY and right <= known-DAY and
          1 <= len(samples) <= 70*24, 'unsupported or late calibration window')
    by_time = {}
    previous = None
    for row in samples:
        t = instant(row.start)
        check(left <= t < t+HOUR <= right and instant(row.available_at) <= known and
              (previous is None or t >= previous+HOUR), 'incomplete clock or unordered training samples')
        by_time[t] = row
        previous = t
    used_until = left
    for t in by_time:
        local = t.astimezone(ZONE)
        if local.hour != 6 or any((local.minute,local.second,local.microsecond)) or t < used_until:
            continue
        hours = [by_time.get(t+i*HOUR) for i in range(24)]
        if any(h is None for h in hours):
            continue
        check(all((a.end_air, a.end_wall) == (b.air, b.wall) for a,b in zip(hours,hours[1:])),
              'different receiver on a shared clock')
        used_until = t+DAY
        yield hours


def estimate_paths(model, samples, start, stop, cutoff, guard):
    """Keep the exact dark response, jointly estimate the two illuminated responses."""
    require_fitting_optin()
    guard()
    p = model.plant
    to_air = replace(model, plant=replace(p, air_share=1.))
    to_mass = replace(model, plant=replace(p, air_share=0.))
    design, targets, origins = [], [], []
    for day in complete_days(samples, start, stop, cutoff):
        guard()
        origins.append(day[0].start)
        zero = _trajectory(model, day, True)
        direct = _trajectory(to_air, day, False)
        stored = _trajectory(to_mass, day, False)
        observed = [v for sample in day for v in (sample.end_air, sample.end_wall)]
        for a, b, c, v in zip(zero, direct, stored, observed, strict=True):
            design.append([b-a, c-a])
            targets.append(v-a)
    check(len(origins) >= 28, 'insufficient complete daily paths')
    (air, mass), fit = _fit(design, targets)
    total = fsum((air, mass))
    check(isfinite(total) and total > 0, 'no supported positive solar response')
    # Scaling capacity, exchange, losses and background power by the same
    # divisor preserves every dark transition. This is a normalization,
    # not an independently measured capacity or internal heat input.
    plant = Plant(*(v/total for v in (p.ca, p.cm, p.ham, p.hao, p.hmb)), air/total)
    support = dict(method=METHOD, through=stop, known_at=cutoff, origins=origins, fit=fit,
                   normalized_by=total, gain_air_k_per_kwh=air/p.ca, gain_mass_k_per_kwh=mass/p.cm,
                   capacity_identified=False, qualified=False, automatic_actuation=False)
    guard()
    return Estimate(plant, model.assumed_internal_kw/total, model.operator, support)


def train(original, parent, glass, training, guard):
    require_fitting_optin()
    fixed = reopen(original, glass, parent)
    info, parts, digests = training
    through = clock(original['through'])
    first = clock(info['start'])
    check(digests == original['inputs'] and info['grid'] == original['grid_digest']
          and info['dataset'] == original['dataset'], 'different calibration inputs')
    history = observations(parts, info, guard)
    history = {k:r for k,r in history.items() if k < through and r[0] <= FIRST}
    hours, _ = hourly(history, glass, guard, separate=True)
    end, eligible = requirements(first, FIRST, parts, hours)
    check(end == through and len(eligible) == original['training_hours'] and
          max(r.sample.available_at for r in eligible) == clock(original['latest']),
          'training support changed')
    models = {}
    for arm in ARMS:
        source, refusal = fixed[arm]
        check(source is not None and refusal is None, 'unavailable response')
        rows = [CONTRASTS[arm].convert(row) for row in eligible]
        models[arm] = asdict(estimate_paths(source, rows, first, end, FIRST, guard))
    return dict(schema=METHOD, inputs=digests, through=end, cutoff=FIRST, parent=parent, models=models,
                qualified=False, issued=False, selection_allowed=False, automatic_actuation=False)


def read_models(result, expected, original, parent, glass):
    base = reopen(original, glass, parent)
    check(identity(result) == expected and result['schema'] == METHOD and
          result['parent'] == parent and result['inputs'] == original['inputs'] and
          result['through'] == original['through'] and clock(result['cutoff']) == FIRST and
          set(result['models']) == set(ARMS) and
          all(result[k] is False for k in ('qualified','issued','selection_allowed','automatic_actuation')),
          'unmatched daily response')
    models = {k:(None,'outside study') for k in CONTRASTS}
    for arm, data in result['models'].items():
        original_model = base[arm][0]
        op = original_model.operator
        stats = data['support']
        check(data['operator'] == asdict(op) and stats['capacity_identified'] is False and
              stats['through'] == result['through'] and stats['known_at'] == result['cutoff'] and
              28 <= len(stats['origins']) <= 70 and
              all(clock(t)+DAY <= clock(result['through']) for t in stats['origins']),
              'incompatible daily response')
        models[arm] = Estimate(Plant(**data['plant']), data['assumed_internal_kw'], op, stats), None
    return base, models


def summarize(rows, name):
    errors = [d['arms'][name] for d in rows if name in d['arms']]
    days = [e['first_day'] for e in errors if e['first_day']]
    def pair(pairs):
        return [fmean(abs(v[k]) for v in pairs) for k in (0,1)] if pairs else None
    leads = {}
    for h in LEADS:
        if h <= 24:
            values = [e['lead_error_f'][str(h)] for e in errors if str(h) in e['lead_error_f']]
            leads[str(h)] = dict(count=len(values), mae_f=pair(values))
    metrics = dict(endpoint=leads, full=len(days), day_mae_f=pair([d['mae'] for d in days]))
    if days:
        observed = [d['arms']['observation']['first_day'] for d in rows
                    if name in d['arms'] and d['arms'][name]['first_day']]
        paired = list(zip(days, observed, strict=True))
        metrics.update(
            peak_mae_f=fmean(abs(d['high'][1]-o['high'][1]) for d,o in paired),
            cold_error_fh=fmean(d['cold_degree_hours']-o['cold_degree_hours'] for d,o in paired),
            hot_error_fh=fmean(d['hot_degree_hours']-o['hot_degree_hours'] for d,o in paired),
            missed_cold=sum(d['first_below'] is None and o['first_below'] is not None for d,o in paired),
            false_cold=sum(d['first_below'] is not None and o['first_below'] is None for d,o in paired))
    return metrics


def comparison(rows):
    metrics, deltas = {}, {}
    for arm in ARMS:
        changed = arm+'.path'
        for name in (arm,changed):
            metrics[name] = summarize(rows, name)
        days = {}
        for row in rows:
            if row['hours'] == 24:
                errors = row['arms']
                old, new = (errors[k]['first_day']['mae'] for k in (arm,changed))
                days[row['date']] = [y-x for x,y in zip(old,new,strict=True)]
        deltas[arm] = dict(won=sum(d[0] < 0 for d in days.values()), lost=sum(d[0] > 0 for d in days.values()),
                           paired=days)
    return dict(metrics=metrics, differences_f=deltas)


def conditioned(held, original, base, models, guard, glass):
    info, parts, digests = held
    check((parts[0]['site'], parts[0]['epochs']) == (original['site'], original['epochs']),
          'different site or receiver')
    table = observations(parts, info, guard)
    hours, gaps = hourly({t:r for t,r in table.items() if t >= FIRST}, glass, guard, separate=True)
    rows = []
    for date in DAYS:
        guard()
        at = datetime.fromisoformat(date).replace(hour=6,tzinfo=ZONE)
        record = dict(date=date, hours=0, arms={})
        supported = []
        for h in range(24):
            t = at+h*HOUR
            if t not in hours:
                record['reason'] = gaps.get(t, 'outside_grid')
                break
            supported.append(hours[t])
        if supported:
            old, new = (readings(supported, estimates) for estimates in (base,models))
            record['hours'] = len(supported)
            for name in ('observation', 'persistence', *ARMS):
                record['arms'][name] = scoring(old[name], old['observation'], at)
            for name in ARMS:
                record['arms'][name+'.path'] = scoring(new[name], old['observation'], at)
        rows.append(record)
    return dict(inputs=digests, rows=rows, conditions='measured', **comparison(rows))


def main():
    from household_cycle import CycleGuard
    from household_cycle_pressure import PublicationHeadroom
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference',type=Path)
    parser.add_argument('parent')
    parser.add_argument('summary',type=Path)
    parser.add_argument('parts',type=Path,nargs=2)
    parser.add_argument('--held', nargs=2, metavar=('FILE','DIGEST'))
    args = parser.parse_args()
    guard = CycleGuard(PublicationHeadroom().check, deadline=monotonic()+17)
    guard()
    glass = specification_at_review()
    original = loads(read(args.reference, 65536))
    blocks = inputs(args.summary, args.parts, guard)
    if args.held is None:
        report = train(original, args.parent, glass, blocks, guard)
    else:
        path, digest = args.held
        fit = loads(read(Path(path), 65536))['result']
        base, models = read_models(fit, digest, original, args.parent, glass)
        report = conditioned(blocks, original, base, models, guard, glass)
        report.update(schema='earthship-conditional-path-review/v1', parent=args.parent, fit=digest,
                      qualified=False, issued=False, selection_allowed=False, automatic_actuation=False)
    guard()
    raw = canonical(dict(result=report, digest=identity(report)))
    check(len(raw) <= (1024**2 if args.held else 65536), 'oversized report')
    print(raw.decode())


if __name__ == '__main__':
    main()
