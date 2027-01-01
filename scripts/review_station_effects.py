"""Attribute morning errors in a frozen hallway response, using later station data.

The output is conditional on the original daylight mask and initial observer.
No fitting, intervention, corrected forecast or physical attribution follows.
The local light channel has no independent absolute irradiance calibration.
"""
from datetime import timedelta
from pathlib import Path
from statistics import fmean

from hallway_curves import HOUR, STEP, hourly, predict
from household.codec import identity
from household.state_fields import clock
from review_thermal_inputs import channel_failures, check
from thermal_model import dataset
from thermal_model.temperature_history import _validate_sensor_receipt

OFFSET = timedelta(seconds=15)
HOURS = 10
RULE = 'earthship-hallway-weather-effects/v1'


def light_buckets(points, start, end):
    """Align the raw station samples to [issue + n*5min, issue + (n+1)*5min).

    The training reader normally floors to the UTC five-minute grid. Translate
    both edges for bucketing only. Keep its original median and range rules.
    Return observed cells only, including genuine zeroes. Do not fill gaps.
    """
    check(start.second == end.second == 15 and start.minute % 5 == end.minute % 5 == 0
          and start.microsecond == end.microsecond == 0 and 0 < (end-start)/STEP <= 31*24*12,
          'expected contiguous five-minute intervals at 15 seconds past the minute')
    rows = [(t-OFFSET,v) for t,v in points if start <= t < end]
    cells, _, _, _, observed, _ = dataset._bucket_series(
        {'radiation':rows}, start-OFFSET, end-OFFSET)
    excluded = dataset._range_failures(cells, (), include_radiation=True)
    return {t+OFFSET+STEP:v for t,v in observed['radiation'].items() if t not in excluded}


def station(table, first, through, *, guard):
    """Read only the original non-overlapping segments of a verified training input.

    A temperature receipt must remain valid at the requested +15 s endpoint.
    Track stream changes even within a single hardware epoch. The station
    proxy and outdoor temperature need not have the same coverage.
    """
    from native_thermal_artifact import LIMITS
    from thermal_model.training_inputs import read_training_inputs_v2

    check(0 < (through-first)/HOUR <= 31*24 and
          clock(table['sources'][0]['start']) <= first < through <=
          clock(table['sources'][-1]['end']) <= clock(table['assessed_at']), 'unsupported station interval')
    cells, light, snapshots = {}, [], []
    epoch = table['sensor_epochs']['outdoor']
    left = clock(table['sources'][0]['start'])
    for ref in table['sources']:
        guard()
        right = clock(ref['end'])
        check(clock(ref['start']) <= left < right, 'gap in station evidence')
        if left < through and right > first-OFFSET:
            s = read_training_inputs_v2(Path(ref['snapshot']), maximum_bytes=LIMITS['snapshot'])
            check(s['snapshot_sha256'] == ref['snapshot_sha256'] and
                  clock(s['start']) <= left < right <= clock(s['end']) <=
                  clock(s['captured_at']) <= clock(table['assessed_at']), 'wrong station evidence')
            snapshots.append([ref['snapshot_sha256'],s['captured_at']])
            seen, bad = channel_failures(s)
            for t,r in s['temperature_grids']['outdoor']:
                at = clock(t)
                if not (left <= at < right and first < at+OFFSET <= through):
                    continue
                check(at+OFFSET not in cells, 'duplicate outdoor endpoint')
                cells[at+OFFSET] = (None,None)
                if r is None:
                    continue
                _validate_sensor_receipt(r,at,sensor_epoch=epoch)
                if (at not in bad['outdoor'] and clock(r['validUntil']) > at+OFFSET and
                        seen['outdoor'].get(at) == r['temperatureF']):
                    cells[at+OFFSET] = (r['temperatureF'], r['streamEpoch'])
            for t,v in s['series_by_role']['radiation']:
                at = clock(t)
                if left <= at < right and first <= at < through:
                    light.append((at,v))
        left = right
    guard()
    check(len(cells)==(through-first)//STEP, 'missing outdoor source rows')
    return dict(epoch=epoch, temperatures=cells, sunlight=light_buckets(light,first,through),
                snapshots=snapshots,assessed=clock(table['assessed_at']))


def features(row, source):
    """Require complete hours. Suppress only the unsupported counterfactual."""
    origin = clock(row['issue'])
    thermal = row['solar_context']['thermal']
    steps = thermal['conditioned_steps']
    check(source['epoch'] == row['epochs']['outdoor'] and origin+HOURS*HOUR <= source['assessed']
          and len(steps)==288 and thermal['step_fields']==['end','outdoor_f','radiation_wm2','elevation','azimuth']
          and clock(thermal['source']['origin'])==origin and clock(thermal['source']['available_by'])<=origin,
          'station, forecast or date mismatch')
    rows = {k:[] for k in ('original','light','outdoor','both')}
    streams = set()
    lit_count = received = outside = 0
    for index, (stamp,temp,flux,angle,_) in enumerate(steps,1):
        t = clock(stamp)
        check(t == origin+index*STEP and -90 <= angle <= 90 and temp is not None and flux is not None,
              'incomplete issued step')
        lit = angle > 0
        rows['original'].append((temp,flux,lit))
        if index > HOURS*12:
            continue
        actual, stream = source['temperatures'][t]
        observed = source['sunlight'].get(t) if lit else 0.
        if actual is not None:
            streams.add(stream)
        lit_count += lit
        received += lit and observed is not None
        outside += actual is not None
        rows['light'].append((temp,observed,lit))
        rows['outdoor'].append((actual,flux,lit))
        rows['both'].append((actual,observed,lit))
    coverage = dict(lit=lit_count, light_cells=received, outdoor_cells=outside, outdoor_streams=len(streams))
    result = {}
    for name, values in rows.items():
        if ((name in ('light','both') and received!=lit_count) or
                (name in ('outdoor','both') and (len(streams)!=1 or outside!=HOURS*12))):
            continue
        result[name] = [hourly(values[i:i+12]) for i in range(0,len(values),12)]
    return result, coverage


def errors(predicted, measured):
    check(len(predicted)==len(measured)==HOURS, 'different score horizons')
    diffs = [x-y for x,y in zip(predicted,measured,strict=True)]
    return dict(mae=fmean(map(abs,diffs)), bias=fmean(diffs),
                high=max(predicted),high_error=max(predicted)-max(measured),
                peak_hours=predicted.index(max(predicted))-measured.index(max(measured)),
                at_end=diffs[-1],first_hour_over_two_f=next((i for i,v in enumerate(diffs,1) if v>2),None))


def response(row, source, outcomes, coefficients, *, guard):
    guard()
    fields = ('day','state','bundle')
    check(row['status']=='reproduced' and all(row[k]==outcomes[k] for k in fields)
          and outcomes['input']==identity(row) and clock(row['issue'])==clock(outcomes['issue'])
          and clock(outcomes['measurement_time']) >= clock(row['issue'])+HOURS*HOUR
          and clock(row['issue']) <= clock(row['confirmed_at']) < clock(row['issue'])+HOUR and row['published_points_matched']==24
          and row['scenario']=='baseline' and 1<=len(coefficients)<=3
          and set(coefficients)<={'issued','direct','aligned'}, 'different issue')
    inputs, support = features(row,source)
    air, mass = [row['initial'][k+'_f'] for k in ('air','mass')]
    receipt = row['original_receipts']['mass']
    _validate_sensor_receipt(receipt,clock(row['issue']),sensor_epoch=row['epochs']['mass'])
    arms = {}
    for name,p in coefficients.items():
        guard()
        check(len(row[name])==24 and all(clock(v['at'])==clock(row['issue'])+i*HOUR
              for i,v in enumerate(row[name],1)), 'mismatched forecast times')
        original = predict(p,air,mass,inputs['original'])
        check(original==[(v['air_f'],v['mass_f']) for v in row[name]], 'original trajectory differs')
        trials = {'original':original[:HOURS]}
        for what,weather in inputs.items():
            if what!='original':
                trials[what]=predict(p,air,mass,weather)
        trials['wall_start'] = predict(p,air,receipt['temperatureF'],inputs['original'][:HOURS])
        measurements = {}
        for i,role in enumerate(('air','mass')):
            data = outcomes['roles'][role]
            observed = data['temperature_f'][:HOURS]
            check(len(observed)==HOURS and list(data['predictions'][name])==[v[i] for v in original],
                  'unrelated outcome pairing')
            if None in observed:
                continue
            check(data['support'][:HOURS]==['measured']*HOURS, 'unsupported outcome')
            measurements[role] = {k:errors([v[i] for v in path],observed) for k,path in trials.items()}
        arms[name] = dict(model=identity(p),paths=trials,errors=measurements)
    result = dict(schema=RULE,day=row['day'],inputs=identity(row),outcomes=identity(outcomes),
                  source=source['snapshots'],measured_on=source['assessed'],
                  models=arms,coverage=support,training_allowed=False,promotion_allowed=False,
                  automatic_actuation=False,retrospective=True)
    return dict(result,digest=identity(result))
