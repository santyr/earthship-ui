"""Compare a *pinned* development run to independent hallway and wall receipts.

The clock grid is the one issued, never a nearby five-minute reading. A missing
observation prevents a daily extreme without invalidating other leads. No
fitting, publication, action evidence or uncertainty bounds are inferred here.
"""
from datetime import timedelta
from math import fsum, sqrt
from statistics import fmean

from household.codec import identity
from household.state_fields import clock
from review_heat_transfer import DAYS, FIRST, HOUR
from review_issued_heat import RULE
from review_thermal_inputs import check
from score_hallway_extension import _matched
from thermal_model.recent_cycles import compare_v2, temperature

ROLES = ('air', 'mass')
LEADS = (1, 3, 6, 12, 24)
COUNT = 24
ARMS = ('glass', 'horizontal', 'conditioned_horizontal', 'no_sun', 'wall_mixed', 'no_mass_outdoor')
SERIES = ('issued', 'persistence', 'recent', 'direct', 'aligned', *ARMS)
BOUNDS = dict(cold=70., hot=76.)  # fixed diagnostic band in °F, never a policy update


def _sequence(path, field, at):
    check(len(path) == COUNT, 'incomplete original or fitted path')
    values = []
    for index, item in enumerate(path, 1):
        check(clock(item['at']) == at + index*HOUR, 'target changed')
        values.append(temperature(item[field]))
    return values


def _paths(row, trial, fit, t):
    check(row['status'] == 'reproduced' and row['published_points_matched'] == COUNT and
          row['scenario'] == 'baseline' and t <= clock(row['confirmed_at']) < t + HOUR,
          'unconfirmed issue')
    paths = {r: {m: _sequence(row[m], r+'_f', t) for m in ('issued', 'direct', 'aligned')}
             for r in ROLES}
    for r in ROLES:
        receipt = row['original_receipts'][r]
        check(_matched(receipt, t, row['epochs'][r], receipt['streamEpoch']) == 'measured',
              'wrong starting epoch')
        paths[r]['persistence'] = [temperature(receipt['temperatureF'])]*COUNT
        paths[r]['recent'] = []
    if 'unavailable' in trial:
        check(trial['unavailable'] == 'no_original_pair' and
              row['solar_context']['electrical']['status'] != 'matched', 'unexpected exclusion')
        for p in paths.values():
            p.update({arm: [None]*COUNT for arm in ARMS})
        return paths
    body = {k:v for k,v in trial.items() if k != 'review_id'}
    check(identity(body) == trial['review_id'] and trial['fit'] == fit and
          all(trial[f] is False for f in ('training_allowed', 'selection_allowed',
                                          'automatic_actuation', 'calibration', 'issued_challengers'))
          and trial['state'] == row['state'] and trial['bundle'] == row['bundle']
          and t == clock(trial['origin']), 'changed trial or release')
    runs = trial['trajectories_f']
    check(set(runs) == {*ARMS, 'issued', 'persistence'}, 'different alternatives')
    for arm, series in runs.items():
        check(len(series) <= COUNT and all(len(pair)==2 for pair in series), 'unexpected lead')
        for i, r in enumerate(ROLES):
            values = [temperature(pair[i]) for pair in series]
            if arm in paths[r]:
                check(values == paths[r][arm], 'changed issued start or original')
            else:
                paths[r][arm] = values + [None]*(COUNT-len(values))
    return paths


def _events(v):
    """Return elapsed endpoint offsets. Distinguish never from an unknown day."""
    return dict(cold=next((i for i,x in enumerate(v,1) if x < BOUNDS['cold']), None),
                hot=next((i for i,x in enumerate(v,1) if x > BOUNDS['hot']), None))


def errors(measured, predicted, role):
    check(len(measured) == len(predicted) == COUNT and role in ROLES, 'wrong comparison grid')
    signed = [None if y is None or p is None else p-y for y,p in zip(measured, predicted)]
    if None in signed:
        return dict(hourly=signed, daily=None)
    summary = dict(bias=fmean(signed), mae=fmean(map(abs,signed)), rmse=sqrt(fmean(d*d for d in signed)),
                   high=max(predicted)-max(measured), overnight_change=signed[-1]-signed[11],
                   low=min(predicted)-min(measured), high_time=predicted.index(max(predicted))-measured.index(max(measured)),
                   night_low=min(predicted[12:])-min(measured[12:]))
    if role == 'air':
        actual, expected = _events(measured), _events(predicted)
        # Endpoint degree-hours on the same elapsed hourly grid, no imputation.
        def outside(x):
            return max(BOUNDS['cold']-x, 0., x-BOUNDS['hot'])
        summary['discomfort_error_f_hours'] = fsum(map(outside,predicted))-fsum(map(outside,measured))
        summary['crossings'] = {}
        for name, when in actual.items():
            estimate = expected[name]
            summary['crossings'][name] = dict(observed_h=when, predicted_h=estimate,
                missed=when is not None and estimate is None, false_alarm=when is None and estimate is not None,
                error_h=None if estimate is None or when is None else estimate-when)
    return dict(hourly=signed, daily=summary)


def score(row, trial, *, fit, read, assessed, guard):
    """read returns a selected receipt, None for absent, or raises LookupError for unqueried."""
    day = row['day']
    check(day in DAYS and trial['day'] == day and trial['schema'] == RULE and
          trial['inputs'] == identity(row), 'wrong original or cohort')
    result = dict(day=day, input=trial['inputs'], comparison='unqualified', fit=fit,
                  measurement_time=assessed, training_allowed=False, selection_allowed=False,
                  automatic_actuation=False)
    if row['status'] == 'unresolved_index':
        check(trial.get('unavailable') == 'no_original_pair', 'no issued origin')
        return dict(result, status='unresolved_index')
    start = clock(row['issue'])
    check(start == FIRST + timedelta(days=DAYS.index(day), seconds=15)
          and start + COUNT*HOUR + timedelta(minutes=5) <= assessed,
          'wrong or not yet mature origin')
    paths = _paths(row, trial, fit, start)
    result.update(status=trial.get('unavailable', 'paired'), state=row['state'], bundle=row['bundle'],
                  issue=start, revision=row['model'], trial=trial.get('review_id'), roles={})
    for role in ROLES:
        epoch = row['epochs'][role]
        stream = row['original_receipts'][role]['streamEpoch']

        def historical(points, at):
            check(at == start and all(p < start for p in points), 'later evidence in prior cycles')
            out = []
            for when in points:
                packet = read(role, when, at)
                status = _matched(packet, when, epoch, stream)
                out.append((when, packet if status == 'measured' else None))
            return out

        forecasts = paths[role]
        y, support, receipts, recent = [], [], [], []
        for h in range(1,COUNT+1):
            guard()
            target = start+h*HOUR
            packet = read(role, target, assessed)
            status = _matched(packet, target, epoch, stream)
            support.append(status)
            receipts.append(None if packet is None else identity(packet))
            y.append(packet['temperatureF'] if status == 'measured' else None)
            try:
                reference = compare_v2(issue=start, target=target, grid_reader=historical,
                                       current_f=forecasts['persistence'][0], sensor_epoch=epoch)
            except MissingHistory:
                # Evidence outside the retained review grid was never queried.
                reference = dict(status='earlier_grid_not_retained', prediction_f=None)
            forecasts['recent'].append(reference['prediction_f'])
            recent.append({k:v for k,v in reference.items() if k != 'policy'})
        result['roles'][role] = dict(temperature_f=y, receipts=receipts, support=support,
                                     recent=recent, predictions=forecasts, errors={
                                         k: errors(y, forecasts[k], role) for k in SERIES})
    return result


class MissingHistory(LookupError):
    """A declared observation window was never queried. Distinct from a measured gap."""
