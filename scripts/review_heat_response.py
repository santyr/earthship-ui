"""Retrospective, conditional heat response on verified HOME receiver grids.

No provider access, model writes or inference of individual shade positions.
Use review_thermal_inputs for extraction and receiver qualification first.
All start states and all post-origin weather here are observed, not forecasts.
"""
import argparse
from collections import Counter
from dataclasses import asdict, dataclass, replace
from datetime import timedelta
from hashlib import sha256
from math import fsum
from pathlib import Path
from statistics import fmean
import time

from household.codec import canonical, identity, loads
from household.glazing import collect, specification
from household.solar_planes import total_only, transpose
from household.state_fields import clock
from thermal_model.heat_balance import Wall, LEADS, discomfort
from thermal_model.heat_identification import Sample, fit, ZONE, HOUR
from review_thermal_inputs import read, check, STEP

DAY = timedelta(days=1)
LIMIT = 70*24*12
CONFIG = Path(__file__).resolve().parents[1]/'openhab'
FORMAT = 'target,air_f,mass_f,outdoor_f,station_proxy_w_m2,elevation_deg,azimuth_deg'


@dataclass(frozen=True, slots=True)
class Hour:
    sample: Sample
    horizontal_kw: float
    beam_kw: float
    diffuse_kw: float
    reflected_kw: float
    incident_kw: float


def celsius(f):
    return (f-32.)*5./9.


def fahrenheit(c):
    return c*9./5.+32.


def observations(segments, original, guard):
    """Rebind every sampled clock, availability barrier and validated table."""
    n = 0
    start = end = clock(original['start'])
    site = epochs = None
    table = {}
    for i, part in enumerate(segments):
        guard()
        if not i:
            site, epochs = part['site'], part['epochs']
        left, right, known = map(clock, (part['start'], part['end'], part['available_at']))
        grid = part['grid']
        check(i < 10 and part['schema'] == 'earthship-private-thermal-grid/v1' and
              part['dataset'] == original['dataset'] and part['columns'] == FORMAT and
              part['site'] == site and part['epochs'] == epochs and part['part'] == i and
              part['automatic_actuation'] is False and end == left < right <= known <= clock(original['assessed_at'])
              and len(grid)*STEP == right-left and n+len(grid) <= LIMIT and
              identity(grid) == part['grid_digest'], 'inconsistent grid or knowledge time')
        for row in grid:
            check(len(row) == 7 and clock(row[0]) == end, 'unmatched receiver clock')
            table[end] = (known, row)
            end += STEP
            n += 1
    check(table and end == clock(original['end']) and len(segments) == original['blocks'] and
          start.minute == start.second == start.microsecond == 0 and n % 12 == 0,
          'expected complete dated source blocks')
    # Protect against any change in dropped overlap, daylight mask or grid roles.
    back = [[*r[:5], r[5] > 0] for _, r in table.values()]
    check(identity(back) == original['grid'], 'not the verified learner observations')
    if any('channels' in part for part in segments):
        for part in segments:
            evidence = part.get('channels', {})
            check(evidence.get('schema') == 'earthship-channel-evidence/v1' and
                  evidence['digest'] == identity(evidence['exclusions']) and
                  len(evidence['exclusions']) <= len(part['grid']), 'inconsistent channel receipts')
            previous = None
            for at, values, refused in evidence['exclusions']:
                t = clock(at)
                check(clock(part['start']) <= t < clock(part['end']) and
                      (previous is None or t > previous), 'unbound channel row')
                known, row = table[t]
                check(row[1:5] == [None]*4 and len(values) == 4 and refused and
                      set(refused) <= {'air', 'mass', 'outdoor', 'radiation'}, 'not a joint exclusion')
                for role, value in zip(('air','mass','outdoor','radiation'), values, strict=True):
                    if role == 'radiation' and row[5] <= 0:
                        check(value == 0, 'modeled night')
                    elif value is not None:
                        check(role not in refused and type(value) in (float, int) and
                              (0 <= value <= 1600 if role == 'radiation' else -40 <= value <= 140),
                              'invalid or rejected channel')
                table[t] = (known, [at, *values, *row[5:]])
                previous = t
    return table


def heat(grid, left, glass, *, separate=False):
    """Integrate original five-minute samples, with a separate diagnostic for gaps."""
    samples = [grid[left+j*STEP] for j in range(12)]
    # Intermediate state readings never drive this open-loop transition.
    # The strict original study additionally required them as coverage.
    first = 3 if separate else 1
    valid = [r for _, r in samples if None not in r[first:]]
    if separate and None in samples[0][1][1:3]:
        return None, 'missing_start'
    endpoint = grid.get(left+HOUR)
    if not endpoint or None in endpoint[1][1:3]:
        return None, 'missing_end'
    if len(valid) < 12:
        return None, 'ten_or_eleven' if len(valid) >= 10 else 'less_than_ten'
    known = max(endpoint[0], *(t for t, _ in samples))
    air, wall = valid[0][1:3]
    end_air, end_wall = endpoint[1][1:3]
    dose, horizontal = [], []
    for at, _, _, _, light, el, az in valid:
        check(el > 0 or light == 0, 'nonzero solar input in a dark sample')
        # Local light already experienced the local horizon. Masking again
        # would remove direct sunlight twice. This proxy is not calibrated GHI.
        _, local = total_only(light, el, clock(at).astimezone(ZONE).timetuple().tm_yday, False)
        try:
            incident = transpose(local, el, az, glass.plane)
        except ValueError:
            # An implausible near-horizon decomposition cannot support this hour.
            if local.dni > 2000:
                return None, 'unsupported_beam'
            raise
        dose.append(collect(glass, incident))
        horizontal.append(light*glass.beam_shgc[0])
    def kw(values):
        return fsum(values)*glass.area_m2/12000.
    beam, sky, ground, incoming = (kw(getattr(x, k) for x in dose) for k in
                                   ('direct_w_th_m2','diffuse_w_th_m2','ground_w_th_m2','incident_w_m2'))
    outdoor = celsius(fmean(r[3] for r in valid))
    sample = Sample(left, known, celsius(air), celsius(wall), celsius(end_air), celsius(end_wall),
                    outdoor, outdoor, fsum((beam, sky, ground)), all(r[5] <= 0 for r in valid))
    return Hour(sample, kw(horizontal), beam, sky, ground, incoming), None


def hourly(grid, glass, guard, *, separate=False):
    hours, gaps = {}, {}
    for i, t in enumerate(grid):
        if i % 12:
            continue
        if i % 240 == 0:
            guard()
        row, reason = heat(grid, t, glass, separate=separate)
        if row:
            hours[t] = row
        else:
            gaps[t] = reason
    return hours, gaps


@dataclass(frozen=True, slots=True)
class Contrast:
    ratio: float = 10.
    operator: Wall = Wall(0., 0.)
    fraction: float = 1.
    horizontal: bool = False
    mass_boundary: bool = True

    def convert(self, row):
        solar = row.horizontal_kw if self.horizontal else row.sample.heat
        return replace(row.sample, heat=solar*self.fraction)


CONTRASTS = {
    'glass': Contrast(), 'horizontal': Contrast(horizontal=True),
    'light_scale': Contrast(fraction=.75), 'small_mass': Contrast(ratio=3.),
    'large_mass': Contrast(ratio=30.), 'wall_mixed': Contrast(operator=Wall(.2, 0.)),
    'wall_offset': Contrast(operator=Wall(0., 1.)), 'no_mass_outdoor': Contrast(mass_boundary=False)
}


def requirements(first, cutoff, segments, hours):
    """Fit on complete previously available blocks. Do not slide within a block."""
    ends = [clock(p['end']) for p in segments if clock(p['available_at']) <= cutoff and
            clock(p['end']) <= cutoff-DAY]
    end = max(ends, default=first)
    if end-first < 42*DAY:
        return None
    training = [r for t, r in hours.items() if first <= t < end and r.sample.available_at <= cutoff]
    return end, training


def estimates(training, start, end, cutoff, guard):
    result = {}
    for name, variant in CONTRASTS.items():
        guard()
        try:
            m = fit([variant.convert(h) for h in training], ratio=variant.ratio, operator=variant.operator,
                    from_time=start, through=end, cutoff=cutoff, mass_boundary=variant.mass_boundary, guard=guard)
            result[name] = (m, None)
        except ValueError as error:
            if str(error) not in ('unobserved rate', 'unidentified heat rates',
                                  'insufficient distinct measured days, night cooling or daylight',
                                  'no identifiable positive temperature response to sun', 'incomplete equations'):
                raise
            result[name] = (None, str(error))
    return result


def readings(hours, models):
    """Independent observation, hold and conditional paths. Never reset at a target."""
    first = hours[0].sample
    paths = {}
    for name in ('observation','persistence',*CONTRASTS,'no_sun','extra_loss'):
        model_name = 'glass' if name in ('no_sun','extra_loss') else name
        if model_name in CONTRASTS:
            estimate, _ = models[model_name]
            if estimate is None:
                continue
            op = estimate.operator
            state = op.inverse(first.air, first.wall)
            if name == 'extra_loss':
                estimate = replace(estimate, plant=replace(estimate.plant, hao=2*estimate.plant.hao))
        trajectory = [[first.air, first.wall]]
        for row in hours:
            x = row.sample
            if name == 'observation':
                pair = [x.end_air, x.end_wall]
            elif name == 'persistence':
                pair = [first.air, first.wall]
            else:
                sample = CONTRASTS[model_name].convert(row)
                if name == 'no_sun':
                    sample = replace(sample, heat=0.)
                balance = estimate.simulate(state, sample)
                state = balance.state
                pair = [state.air, op.predicted(state)]
            trajectory.append(pair)
        paths[name] = trajectory
    return paths


def scoring(trace, obs, origin):
    errors = [[fahrenheit(a)-fahrenheit(b) for a,b in zip(pair, actual, strict=True)]
              for pair, actual in zip(trace, obs, strict=True)]
    endpoint = {str(h): errors[h] for h in LEADS if h < len(trace)}
    day = {}
    if len(trace) >= 25:
        points = [(origin+i*HOUR,pair[0]) for i,pair in enumerate(trace[:25])]
        # Compare only sampled excursions and supported point interpolation.
        band = discomfort(points, lower=celsius(70.), upper=celsius(76.))
        for key in ('low','high'):
            t,v = band[key]
            day[key] = (t, fahrenheit(v))
        day.update(first_below=band['first_below'], first_above=band['first_above'],
                   cold_degree_hours=band['cold_k_hours']*1.8, hot_degree_hours=band['hot_k_hours']*1.8)
        day['mae'] = [fmean(abs(e[k]) for e in errors[1:25]) for k in range(2)]
        day['bias'] = [fmean(e[k] for e in errors[1:25]) for k in range(2)]
    return dict(lead_error_f=endpoint, first_day=day or None)


def scheduled(first, end):
    day = first.astimezone(ZONE).replace(hour=6, minute=0, second=0, microsecond=0)
    while day.astimezone(first.tzinfo) <= end:
        if day >= first:
            yield day.astimezone(first.tzinfo)
        day += DAY


def trial(segments, summary, glass, guard):
    table = observations(segments, summary, guard)
    separate = 'channels' in segments[0]
    hours, gaps = hourly(table, glass, guard, separate=separate)
    first, end = clock(summary['start']), clock(summary['end'])
    cache, fits, rows = {}, {}, []
    for cutoff in scheduled(first, end):
        guard()
        day = cutoff.astimezone(ZONE).date().isoformat()
        row = dict(date=day, origin=cutoff, design=day in ('2026-12-16','2026-12-22','2026-12-23'))
        rows.append(row)
        inputs = requirements(first, cutoff, segments, hours)
        if inputs is None:
            row.update(reason='too_little_available_history')
            continue
        through, training = inputs
        # The last endpoint of a batch can sit in a later file.
        key = identity(dict(end=through, hours=[s.sample.start for s in training]))
        if key not in cache:
            cache[key] = estimates(training, first, through, cutoff, guard)
            fits[key] = {k: asdict(result) if result else dict(refused=reason)
                         for k,(result,reason) in cache[key].items()}
        test = []
        for i in range(72):
            t = cutoff+i*HOUR
            if t not in hours:
                row['stopped_by'] = gaps.get(t,'outside_retained_grid')
                break
            test.append(hours[t])
        row.update(fit=key, consecutive_hours=len(test))
        if not test:
            continue
        paths = readings(test, cache[key])
        row.update(errors={k: scoring(path,paths['observation'],cutoff) for k,path in paths.items()})
        if len(test) >= 24:
            row['collection_kwh'] = {k: fsum(getattr(s,k) for s in test[:24])
                                     for k in ('incident_kw','beam_kw','diffuse_kw','reflected_kw','horizontal_kw')}
            row['paths_f'] = {k: [[fahrenheit(a), fahrenheit(w)] for a,w in v[:25]] for k,v in paths.items()}
    return dict(schema='earthship-offline-heat-response/v2' if separate else 'earthship-offline-heat-response/v1',
                dataset=summary['dataset'], glazing=glass.configuration_id,
                assumptions_at=glass.effective_at, complete_hours=len(hours), rejected=Counter(gaps.values()),
                conditional='later_station_and_outdoor_samples', issues_reproduced=False, calibration=False,
                qualified=False, control_allowed=False, selection_allowed=False, thermal_soc=None, fits=fits, rows=rows)


def comparison(results):
    rows = results['rows']
    groups = {}
    for name in ('persistence', *CONTRASTS, 'no_sun', 'extra_loss'):
        series = [(r['date'],r['errors'][name]) for r in rows if name in r.get('errors',{})]
        by_lead = {}
        for h in LEADS:
            pairs = [v['lead_error_f'][str(h)] for _,v in series if str(h) in v['lead_error_f']]
            by_lead[str(h)] = dict(count=len(pairs), mae_f=[fmean(abs(x[k]) for x in pairs)
                                    for k in range(2)] if pairs else None)
        days = {d:v['first_day'] for d,v in series if v['first_day']}
        groups[name] = dict(leads=by_lead,
                            first_day_mae_f=[fmean(s['mae'][k] for s in days.values()) for k in range(2)]
                            if days else None,
                            air_mae_by_date={d:v['mae'][0] for d,v in days.items()})
    return groups


def main():
    from household_cycle import CycleGuard
    from household_cycle_pressure import PublicationHeadroom
    from thermal_model.offline_training import require_fitting_optin
    require_fitting_optin()
    guard = CycleGuard(PublicationHeadroom().check, deadline=time.monotonic()+20)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('summary', type=Path)
    p.add_argument('inputs', type=Path, nargs='+')
    args = p.parse_args()
    guard()
    check(1 <= len(args.inputs) <= 10, 'bounded receipt files required')
    raw = read(args.summary, 65536)
    original = loads(raw)
    binding = [sha256(raw).hexdigest()]
    segments = []
    for f in args.inputs:
        guard()
        raw = read(f, 4 << 20)
        binding.append(sha256(raw).hexdigest())
        parts = raw.splitlines()
        check(1 <= len(parts) <= 10 and len(segments)+len(parts) <= 10, 'excess receipt blocks')
        segments.extend(map(loads, parts))
    glass = specification(loads((CONFIG/'household-glazing.json').read_bytes()),
                          loads((CONFIG/'shade-observation-inventory.json').read_bytes()))
    out = trial(segments, original, glass, guard)
    out.update(comparison=comparison(out), inputs=binding)
    guard()
    body = canonical(out)
    check(len(body) < 2 << 20, 'oversized private study')
    print(body.decode())


if __name__ == '__main__':
    main()
