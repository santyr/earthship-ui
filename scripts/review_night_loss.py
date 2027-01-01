"""Night-only loss diagnostic on the selected temperature grids.

Normalize the air capacity to one. The outdoor coefficient can increase
linearly with measured speed. Do not treat these ratios as calibrated kW,
or as identifying ventilation, occupancy or the contribution of the glass.
"""
import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import fmean
from time import monotonic

from household.codec import canonical, identity
from household.state_fields import clock
from paired_error import Target, paired
from review_heat_response import CONTRASTS, fahrenheit, hourly, observations
from review_heat_transfer import FIRST, inputs, specification_at_review
from review_thermal_inputs import check
from station_night import reopen, HOUR
from thermal_model.heat_balance import Forcing, Plant, advance, quantity, instant
from thermal_model.heat_identification import _fit
from thermal_model.offline_training import require_fitting_optin

UTC = timezone.utc
DAY = timedelta(days=1)
HOURS = (1,3,6,10)
NIGHTS = tuple(datetime(2026,12,2,3,tzinfo=UTC)+k*DAY for k in range(29))


@dataclass(frozen=True)
class Cooling:
    intercept: float
    exchange: float
    internal: float
    boundary: float
    slope: float

    def next(self, state, row, wind, ratio):
        check(0 <= quantity(wind) <= 51 and row.night and row.heat == 0, 'unsupported forcing')
        p = Plant(1., ratio, self.exchange, self.intercept, self.boundary*ratio, 0.)
        return advance(p, state, Forcing(row.start, row.start+HOUR, row.outdoor, row.boundary,
                       0., self.internal, self.slope*wind)).state


def fit_cooling(samples, variant, left, stop, cutoff, guard):
    """Same two equations, same eligible hours. Only the wind column varies."""
    require_fitting_optin()
    left, stop, cutoff = map(instant, (left, stop, cutoff))
    check(42*DAY <= stop-left <= 70*DAY and stop+DAY <= cutoff and 1 <= len(samples) <= 70*24,
          'training window or embargo')
    rows, with_wind, observed = [], [], []
    dates = set()
    previous = None
    for i,(s,wind) in enumerate(samples):
        if not i%96:
            guard()
        at = instant(s.start)
        check(s.night and s.heat == 0 and left <= at <= stop-HOUR and instant(s.available_at) <= cutoff
              and (previous is None or at >= previous+HOUR) and 0 <= quantity(wind) <= 51,
              'require distinct earlier complete dark hours')
        previous = at
        dates.add(at.date())
        a = variant.operator.inverse(s.air,s.wall)
        b = variant.operator.inverse(s.end_air,s.end_wall)
        d = b.mass-b.air
        air = [s.outdoor-b.air, d, 1., 0.]
        mass = [0., -d/variant.ratio, 0., s.boundary-b.mass]
        rows.extend((air,mass))
        with_wind.extend(([*air,wind*air[0]], [*mass,0.]))
        observed.extend((b.air-a.air,b.mass-a.mass))
    check(len(dates) >= 28, 'fewer than 28 measured nights')
    baseline, ref = _fit(rows, observed)
    guard()
    dependent, test = _fit(with_wind, observed)
    guard()
    return (Cooling(*baseline,0.), Cooling(*dependent),
            dict(hours=len(samples), nights=len(dates), constant=ref, wind=test,
                 constant_rates=baseline, wind_rates=dependent))


def assess(times, hours, weather, variant, models):
    """Start once. Break on a coverage gap. Never reset to a subsequent measurement."""
    outcomes = []
    for start in times:
        base = hours.get(start)
        row = dict(start=start, progress=0, break_reason=None, leads={})
        outcomes.append(row)
        if not base:
            row.update(break_reason='starting_conditions')
            continue
        initial = variant.operator.inverse(base.air, base.wall)
        flat = windy = initial
        speeds = []
        seen_humidity = 0
        for k in range(1,max(HOURS)+1):
            at = start+(k-1)*HOUR
            s = hours.get(at)
            speed = weather.get(at,{}).get('mean_m_s')
            if s is None or not s.night or speed is None:
                row.update(break_reason='thermal_grid' if not s else 'sun_up' if not s.night else 'wind')
                break
            check(at == s.start, 'misaligned weather')
            speeds.append(speed)
            seen_humidity += int(weather[at]['humidity_updates']>0)
            flat, windy = (m.next(x,s,speed,variant.ratio) for x,m in zip((flat,windy),models,strict=True))
            row.update(progress=k)
            if k in HOURS:
                row['leads'][str(k)] = dict(measured=fahrenheit(s.end_air), reference=fahrenheit(flat.air),
                        proposed=fahrenheit(windy.air), wall_measured=fahrenheit(s.end_wall),
                        wall_reference=fahrenheit(variant.operator.predicted(flat)),
                        wall_proposed=fahrenheit(variant.operator.predicted(windy)), mean_m_s=fmean(speeds),
                        hours_with_humidity_updates=seen_humidity)
    return outcomes


def score(rows, h):
    targets = []
    for i,r in enumerate(rows):
        case = r['leads'].get(str(h),{})
        key = r['start'].date().isoformat()
        group = 'missing' if not case else 'wind_at_least_2ms' if case['mean_m_s']>=2 else 'less_than_2ms'
        targets.append(Target(key,r['start'],r['start']+h*HOUR, case.get('measured'),case.get('reference'),
                              case.get('proposed'),group,spell=f'block-{i//3}'))
    return paired('conditional_air_f',targets,floor=.5)


def read_grid(paths, guard, training):
    info, segments, pins = inputs(paths[0],paths[1:],guard)
    data = observations(segments, info, guard)
    if training:
        right = max(clock(b['end']) for b in segments if clock(b['available_at']) <= FIRST
                    and clock(b['end']) <= FIRST-DAY)
        check(right.date().isoformat()=='2026-11-28','wrong training end')
        data = {t:r for t,r in data.items() if t < right and r[0] <= FIRST}
    else:
        data = {t:r for t,r in data.items() if t >= NIGHTS[0]}
    hours, _ = hourly(data, specification_at_review(),guard,separate=True)
    return (dict(sources=pins,begin=min(data),end=max(data)+timedelta(minutes=5),
                 epochs=segments[0]['epochs'],site=segments[0]['site']),
            {at:h.sample for at,h in hours.items() if h.sample.night})


def review(earlier, later, station, cutoff, guard):
    old, training = read_grid(earlier, guard, True)
    new, test = read_grid(later, guard, False)
    check(old['epochs']==new['epochs'] and old['site']==new['site'], 'different temperature epochs or site')
    obs, pins = reopen(station,guard,cutoff)
    matching = [(r, obs[t]['mean_m_s']) for t,r in training.items() if obs.get(t,{}).get('mean_m_s') is not None]
    cases = {}
    for name in ('glass','small_mass','large_mass','wall_mixed','wall_offset'):
        guard()
        variant = CONTRASTS[name]
        try:
            flat, windy, fit = fit_cooling(matching,variant,old['begin'],old['end'],FIRST,guard)
        except ValueError as e:
            if str(e) not in ('fewer than 28 measured nights','unobserved rate','unidentified heat rates'):
                raise
            cases[name] = dict(unavailable=str(e))
            continue
        rows = assess(NIGHTS,test,obs,variant,(flat,windy))
        cases[name] = dict(fit=fit, rows=rows, breaks=dict(Counter(r['break_reason'] or 'complete' for r in rows)),
                           comparison={str(h):score(rows,h) for h in HOURS})
    result = dict(schema='earthship-overnight-air-loss-review/v1', earlier=old,later=new, station=pins,
                  available_at=cutoff, training_dark=len(training), station_hours=len(obs),
                  wind_hours_coverage_only=sum(x['mean_m_s'] is not None for x in obs.values()),
                  humidity_hours_with_change_or_sample=sum(x['humidity_updates']>0 for x in obs.values()),
                  paired_training=len(matching), cases=cases, station_epoch_verified=False,
                  forecast=False, measurement_health_qualified=False, retrospective=True,
                  usable_for_advice=False, promotion_allowed=False, automatic_actuation=False)
    return dict(result,review_id=identity(result))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--earlier', nargs=3, type=Path, required=True)
    cli.add_argument('--later', nargs=3, type=Path, required=True)
    cli.add_argument('--station', nargs='+', type=Path, required=True)
    cli.add_argument('--cutoff', required=True)
    args = cli.parse_args()
    stop = monotonic()+25
    def guard():
        if monotonic() > stop:
            raise TimeoutError('night review budget')
    print(canonical(review(args.earlier,args.later,args.station,clock(args.cutoff),guard)).decode())


if __name__ == '__main__':
    main()
