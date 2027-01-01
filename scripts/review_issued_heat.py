"""Drive a frozen response with the weather retained by each actual issue.

One native reconstruction, one check against the original raw PV, and one
glass projection. Predictions and outcome acquisition are separate programs.
No corrected forecast is issued. Private inputs and outputs must stay on HOME.
"""
import argparse
from datetime import datetime, timedelta
from hashlib import sha256
from math import fsum, isfinite
import os
from pathlib import Path
from statistics import fmean
from time import monotonic

from household.codec import canonical, identity, loads
from household.solar_receivers import glazing_response
from household.solar_resource import SolarResource
from household.solar_selection import _hourly
from household.state_fields import clock
from household.weather_originals import retained_input_reads
from household_pv_components import array_projection
from review_heat_response import celsius, fahrenheit
from review_array_response import examine
from review_heat_transfer import DAYS, HOUR, ZONE, reopen, specification_at_review
from review_solar_resource import inputs
from review_thermal_inputs import check, read
from thermal_model.heat_balance import Forcing, advance, quantity
from thermal_model.temperature_history import _validate_sensor_receipt

RULE = 'earthship-original-weather-heat-diagnostic/v1'
STEP = timedelta(minutes=5)


def conditioned(thermal, primary, issue, glass):
    """Preserve the independent thermal adapter and its time alignment."""
    origin = thermal['source']
    check(clock(origin['origin']) == issue and clock(origin['issued_at']) <= clock(origin['captured_at'])
          <= clock(origin['available_by']) <= issue, 'late temperature forecast')
    same = all(origin[k] == primary[k] for k in
               ('origin', 'issued_at', 'captured_at', 'available_by', 'snapshot_sha256'))
    grid = thermal['conditioned_steps']
    check(thermal['step_fields'] == ['end','outdoor_f','radiation_wm2','elevation','azimuth']
          and len(grid) == 288, 'thermal step shape changed')
    for i, (t, outdoor, flux, elev, az) in enumerate(grid, 1):
        check(clock(t) == issue+i*STEP and -100 <= quantity(outdoor) <= 150
              and 0 <= quantity(flux) <= 2000 and -90 <= quantity(elev) <= 90
              and 0 <= quantity(az) <= 360, 'invalid conditioned thermal input')
    values = []
    for i in range(0, len(grid), 12):
        span = grid[i:i+12]
        kwh = fsum(r[2] for r in span if r[3] > 0)*glass.area_m2*glass.beam_shgc[0]/12000
        values.append((celsius(fmean(r[1] for r in span)), kwh))
    return values, same


def site(case, glass, electric, guard):
    raw = case['selected_raw']
    engine = SolarResource()
    w = engine.prepare(**case['near'], guard=guard)
    panel = array_projection(engine, w, array=raw['array'], assumptions=raw['assumptions'], guard=guard)
    check(canonical(panel) == canonical(raw), 'different raw PV reproduction')
    response = glazing_response(engine, w, glass, guard=guard, reconstruction=True)
    counts = engine.counts()
    check(counts['planes'] == 2 and counts['windows'] == 1 and
          counts['transpositions'] == 2*len(w.intervals), 'surface work changed')
    hourly = []
    for p, h in zip(_hourly(raw), response['hours'], strict=True):
        totals = h['totals']
        dark = h['unallocated_dark_j_m2']/3_600_000
        horizontal = p['horizontal']-dark
        check(horizontal >= -1e-9, 'night residual exceeds the source integral')
        hourly.append(dict(horizontal=glass.area_m2*glass.beam_shgc[0]*max(0., horizontal),
                           offered=totals['unshaded_heat'] if totals else None,
                           incident=totals['incident_kwh'] if totals else None,
                           dark=dark, gaps=h['gaps']))
    check(electric['projection']['projection_sha256'] == case['selected_projection'],
          'different selected electrical identity')
    trace = dict(solar=w.solar_resource_id, raw=panel['projection_sha256'],
                 glass=response['response_id'], counts=counts)
    return hourly, trace, examine(engine,w,panel,electric,guard)


def continue_one(model, start, at, values):
    """Use a measured initial pair. Unknown forcing stops only that path."""
    if model is None:
        return []
    operator = model.operator
    state = operator.inverse(*start)
    result = []
    for i, (temp, solar) in enumerate(values):
        if solar is None:
            break
        t = at+i*HOUR
        driver = Forcing(t,t+HOUR,temp,temp,solar,model.assumed_internal_kw)
        state = advance(model.plant, state, driver).state
        result.append([fahrenheit(state.air), fahrenheit(operator.predicted(state))])
    return result


def evaluate(case, row, frozen, glass, models, guard):
    at = clock(row['issue'])
    expected = datetime.fromisoformat(row['day']).replace(hour=6,second=15,tzinfo=ZONE)
    check(row['day'] in DAYS and row['status']=='reproduced' and at == case['issue'] == expected
          and row['state'] == case['state'] and row['bundle'] == case['bundle']
          and row['scenario']=='baseline' and row['published_points_matched']==24
          and row['epochs'] == frozen['epochs']
          and clock(frozen['latest']) <= at <= clock(row['confirmed_at']) < at+HOUR,
          'wrong or unconfirmed household issue or sensor epoch')
    baseline = []
    for i, r in enumerate(row['issued'],1):
        check(clock(r['at']) == at+i*HOUR, 'different issued endpoint')
        baseline.append([quantity(r['air_f']),quantity(r['mass_f'])])
    check(len(baseline) == 24, 'partial original')
    measured = []
    for k in ('air','mass'):
        r = row['original_receipts'][k]
        _validate_sensor_receipt(r,at,sensor_epoch=frozen['epochs'][k])
        measured.append(r['temperatureF'])
    check(measured[0] == row['initial']['air_f'], 'different measured start')
    start = list(map(celsius, measured))
    selected = row['solar_context']
    native = selected['electrical']['native']
    expected = case['near']['forecast']
    check(selected['electrical']['status'] == 'matched' and
          all(native[k] == expected[k] for k in native) and
          native['forecast_sha256'] == case['selected_raw']['forecast_sha256'] and
          clock(native['issued_at']) <= clock(native['captured_at']) <=
          clock(native['available_by']) <= at, 'incompatible weather selection')
    steps, compatible = conditioned(selected['thermal'], native, at, glass)
    rows, trace, array = site(case, glass, selected['electrical'], guard)
    check(len(rows) == len(steps), 'solar coverage differs')
    results = dict(issued=baseline, persistence=[measured]*24)
    trace.update(common_snapshot=compatible, thermal=selected['thermal']['source']['forecast_sha256'],
                 weather=native['forecast_sha256'], original_state=row['state'])
    for k in ('glass','horizontal','conditioned_horizontal','no_sun','wall_mixed','no_mass_outdoor'):
        key = {'no_sun':'glass','conditioned_horizontal':'horizontal'}.get(k,k)
        forcing = []
        for (temp, light), sky in zip(steps, rows, strict=True):
            amount = {'no_sun':0., 'conditioned_horizontal':light,
                      'horizontal':sky['horizontal']}.get(k,sky['offered'])
            if not compatible and k not in ('no_sun','conditioned_horizontal'):
                amount = None
            forcing.append((temp,amount))
        results[k] = continue_one(models[key][0],start,at,forcing)
    guard()
    check(all(isfinite(x) for t in results.values() for pair in t for x in pair),
          'nonfinite thermal response')
    record = dict(schema=RULE, fit=frozen['transfer_id'], state=case['state'],
                  origin=at,bundle=case['bundle'],day=row['day'],initial_f=measured,
                  inputs=identity(row),sources=trace,exposure=rows,conditioned=steps,array=array,
                  trajectories_f=results,issued_challengers=False,automatic_actuation=False,
                  training_allowed=False,selection_allowed=False,calibration=False)
    return dict(record, review_id=identity(record))


def main():
    from household_cycle_pressure import PublicationHeadroom
    from household_cycle import CycleGuard
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('store',type=Path)
    p.add_argument('fit',type=Path)
    p.add_argument('digest')
    p.add_argument('issues',type=Path)
    p.add_argument('sha')
    args=p.parse_args()
    guard = CycleGuard(PublicationHeadroom().check, deadline=monotonic()+28)
    guard()
    check(os.statvfs(args.store).f_flag & os.ST_RDONLY, 'read-only store required')
    raw = read(args.issues, 2 << 20)
    check(sha256(raw).hexdigest() == args.sha and 1 <= len(raw.splitlines()) <= 2, 'unverified case list')
    glass = specification_at_review()
    fixed = loads(read(args.fit, 65536))
    models = reopen(fixed,glass,args.digest)
    for line in raw.splitlines():
        guard()
        r = loads(line)
        if r['status'] == 'unresolved_index' or r['solar_context']['electrical']['status'] != 'matched':
            result = dict(schema=RULE, day=r['day'], inputs=identity(r), unavailable='no_original_pair')
        else:
            with retained_input_reads():
                case = inputs(args.store, r['state'], lambda _path=None:guard())
            result = evaluate(case,r,fixed,glass,models,guard)
        body = canonical(result)
        check(len(body) < 65536, 'oversized diagnostic')
        print(body.decode())
        guard()


if __name__ == '__main__':
    main()
