"""Fixed retrospective heat responses. No live models, bindings or promotions.

Freeze on complete original blocks ending in November. Apply identical
coefficients to the December receiver grid and to independent issue-time
weather. Never join the two grids by nearest timestamp.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from time import monotonic

from household.codec import canonical, identity, loads
from household.glazing import specification
from household.state_fields import clock
from review_heat_response import (CONFIG, CONTRASTS, estimates, hourly, observations,
                                  readings, requirements, scoring, comparison)
from review_thermal_inputs import read, check
from thermal_model.heat_balance import Plant, Wall
from thermal_model.heat_identification import HOUR, Estimate, ZONE

FIRST = datetime(2026, 12, 1, 6, tzinfo=ZONE)
DAYS = tuple((FIRST + timedelta(days=i)).date().isoformat() for i in range(29))
RULE = 'earthship-heat-transfer-development/v1'


def inputs(summary, parts, guard):
    raw = read(summary, 65536)
    info = loads(raw)
    hashes = [sha256(raw).hexdigest()]
    blocks = []
    check(1 <= len(parts) <= 10, 'bounded receipt files required')
    for f in parts:
        guard()
        raw = read(f, 4 << 20)
        hashes.append(sha256(raw).hexdigest())
        lines = raw.splitlines()
        check(1 <= len(lines) <= 10-len(blocks), 'excess receipt blocks')
        blocks.extend(map(loads, lines))
    check(all('channels' in b for b in blocks), 'require the native receiver roles separately')
    return info, blocks, hashes


def specification_at_review():
    return specification(loads((CONFIG/'household-glazing.json').read_bytes()),
                         loads((CONFIG/'shade-observation-inventory.json').read_bytes()))


def fit_earlier(summary, segments, hashes, glass, guard):
    first = clock(summary['start'])
    table = observations(segments, summary, guard)
    # Only transform observations available as of the historical cutoff.
    eligible = [clock(b['end']) for b in segments
                if clock(b['available_at']) <= FIRST and clock(b['end']) <= FIRST-timedelta(days=1)]
    check(eligible and max(eligible).astimezone(ZONE).date().isoformat() == '2026-11-28',
          'different training window')
    stop = max(eligible)
    grid = {at: row for at, row in table.items() if at < stop and row[0] <= FIRST}
    # Do not compact time gaps into apparent transitions.
    check(list(grid) == list(table)[:len(grid)] and len(grid) >= (stop-first)//HOUR*12,
          'gap or late training block')
    hours, gaps = hourly(grid, glass, guard, separate=True)
    through, training = requirements(first, FIRST, segments, hours)
    check(through == stop and all(r.sample.start < stop and r.sample.available_at <= FIRST
                                  for r in training), 'training set drift')
    results = estimates(training, first, through, FIRST, guard)
    outcome = {k: asdict(m) if m else dict(refused=reason) for k, (m, reason) in results.items()}
    used = [b for b in segments if clock(b['end']) <= stop]
    return stamp(dict(schema=RULE, dataset=summary['dataset'], site=used[0]['site'], epochs=used[0]['epochs'],
                      grid_digest=summary['grid'], inputs=hashes, snapshot_ids=[b['snapshot'] for b in used],
                      fitted=outcome, training_hours=len(training), refused_hours=len(gaps),
                      as_of=FIRST, through=through, latest=max(t.sample.available_at for t in training),
                      glazing=glass.configuration_id, interpretation='after_the_fact', qualified=False,
                      thermal_soc=None, automatic_actuation=False, selection_allowed=False, issued=False))


def stamp(body):
    return dict(body, transfer_id=identity(body))


def reopen(frozen, glass, expected):
    check(frozen['schema'] == RULE and frozen['transfer_id'] == expected ==
          identity({k:v for k, v in frozen.items() if k != 'transfer_id'})
          and frozen['glazing'] == glass.configuration_id and clock(frozen['as_of']) == FIRST
          and clock(frozen['through']) <= FIRST-timedelta(days=1)
          and clock(frozen['latest']) <= FIRST and set(frozen['fitted']) == set(CONTRASTS)
          and all(frozen[k] is False for k in ('issued', 'qualified', 'selection_allowed', 'automatic_actuation')),
          'unmatched fixed heat response')
    result = {}
    for k, v in frozen['fitted'].items():
        if 'refused' in v:
            result[k] = None, v['refused']
            continue
        data = v['support']
        check(clock(data['through']) == clock(frozen['through']) and clock(data['known_at']) == FIRST
              and data['hours'] == frozen['training_hours'] and data['capacity_identified'] is False,
              'different training input')
        result[k] = Estimate(Plant(**v['plant']), v['assumed_internal_kw'], Wall(**v['operator']), data), None
    return result


def conditional(summary, segments, hashes, glass, frozen, expected, guard):
    models = reopen(frozen, glass, expected)
    check(segments[0]['site'] == frozen['site'] and segments[0]['epochs'] == frozen['epochs'],
          'site or sensor epoch changed')
    table = observations(segments, summary, guard)
    hours, gaps = hourly({t:r for t,r in table.items() if t >= FIRST}, glass, guard, separate=True)
    rows = []
    for d in DAYS:
        guard()
        at = datetime.fromisoformat(d).replace(hour=6, tzinfo=ZONE)
        row = dict(date=d, origin=at, design=d in ('2026-12-16','2026-12-22','2026-12-23'))
        rows.append(row)
        subset = []
        for i in range(24):
            h = at + i*HOUR
            if h not in hours:
                row.update(stopped_by=gaps.get(h, 'outside_grid'))
                break
            subset.append(hours[h])
        row.update(consecutive_hours=len(subset))
        if subset:
            series = readings(subset, models)
            row['errors'] = {k: scoring(v, series['observation'], at) for k,v in series.items()}
            row['exposures'] = [[r.sample.start, r.beam_kw, r.diffuse_kw, r.reflected_kw,
                                 r.horizontal_kw, r.incident_kw, r.sample.outdoor] for r in subset]
    out = dict(schema='earthship-conditional-heat-transfer/v1', fit=expected, inputs=hashes,
               dataset=summary['dataset'], rows=rows, measured_conditioning=True, issued=False,
               qualified=False, selection_allowed=False, automatic_actuation=False)
    out['comparison'] = comparison(out)
    return stamp(out)


def main():
    from household_cycle import CycleGuard
    from household_cycle_pressure import PublicationHeadroom
    from thermal_model.offline_training import require_fitting_optin
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('summary',type=Path)
    p.add_argument('segments',type=Path,nargs='+')
    p.add_argument('--conditional',nargs=2,metavar=('FIT','ID'))
    args = p.parse_args()
    guard = CycleGuard(PublicationHeadroom().check, deadline=monotonic()+18)
    guard()
    info, blocks, pins = inputs(args.summary, args.segments, guard)
    glass = specification_at_review()
    if args.conditional is None:
        require_fitting_optin()
        result = fit_earlier(info, blocks, pins, glass, guard)
    else:
        path, expected = args.conditional
        result = conditional(info, blocks, pins, glass, loads(read(Path(path), 65536)), expected, guard)
    raw = canonical(result)
    check(len(raw) <= (2 << 20 if args.conditional else 65536), 'oversized review')
    guard()
    print(raw.decode())


if __name__ == '__main__':
    main()
