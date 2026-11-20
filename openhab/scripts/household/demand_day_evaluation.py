"""Score one originally available inverter load profile over a Denver meter day."""
from datetime import timedelta
from math import fsum, isfinite

from earthship_energy.ac_evidence import BOUNDS, parse_ac_evidence
from earthship_energy.power_evidence import PowerSequenceError, build_power_intervals
from earthship_energy.power_intervals import account_power_intervals
from household_ac_load_sources import replay_day_source

from .codec import identity
from .multiday_outcomes import _load_epoch
from .multiday_receipt import validate_retention
from .state_fields import clock


def _compare_intervals(profile, intervals, start, end):
    """Integrate the original hourly rates over exactly the measured subintervals."""
    cursor = clock(profile['origin'])
    if cursor > start or cursor+timedelta(hours=len(profile['trajectory'])) < end:
        return {'status':'incomplete_forecast_day'}
    predictions, actuals, seconds, full_predictions = [], [], [], []
    for point in profile['trajectory']:
        stop = clock(point['at'])
        watts = point['mean_ac_w']
        if (stop != cursor+timedelta(hours=1) or type(watts) not in (int,float)
                or not isfinite(watts) or watts < 0):
            raise ValueError('original contiguous hourly inverter forecast required')
        left, right = max(cursor,start), min(stop,end)
        cursor = stop
        if left >= right:
            continue
        meter = account_power_intervals(intervals, window_start=left, window_end=right)
        seconds.append(meter.covered_seconds)
        actuals.append(meter.positive_kwh)
        predictions.append(watts*meter.covered_seconds/3600000)
        full_predictions.append(watts*(right-left).total_seconds()/3600000)
    covered = fsum(seconds)
    elapsed = (end-start).total_seconds()
    # The meter arithmetic sums subsecond durations. Only sub-microsecond
    # floating point residue can be rounded away at these source clocks.
    missing = round(elapsed-covered,6)
    if not 0 <= missing <= elapsed:
        raise ValueError('measured coverage outside the original day')
    actual, predicted = fsum(actuals), fsum(predictions)
    error = predicted-actual if covered else None
    return dict(status='complete' if missing==0 else 'partial_meter_day' if covered else 'missing_meter_day',
        day_seconds=elapsed, missing_meter_seconds=missing, coverage=covered/elapsed,
        predicted_full_day_kwh=fsum(full_predictions), actual_known_kwh=actual if covered else None,
        predicted_on_known_kwh=predicted if covered else None, error_on_known_kwh=error,
        full_day_error_kwh=error if missing==0 else None)


def evaluate_candidate_day(marker, receipt, package, *, store, source, cutoff):
    """Read-only original candidate evaluation. The day source owns DST and receipt clocks."""
    validate_retention(marker,receipt=receipt,package=package,store=store)
    observed = replay_day_source(source)
    start, end = clock(source['window_start']), clock(source['window_end'])
    candidate=receipt['candidate']
    profile=candidate['load']
    if clock(observed['received_at']) > clock(cutoff):
        raise ValueError('meter source unavailable at analysis cutoff')
    body=dict(schema='earthship-inverter-candidate-day/v1',retention_id=marker['retention_id'],
        candidate_id=candidate['candidate_id'],state_id=candidate['state_id'],population=marker['population'],
        start=source['window_start'],end=source['window_end'],source_sha256=source['source_sha256'],
        available_at=marker['available_at'],origin=candidate['origin'],valid_until=candidate['valid_until'],
        assessed_at=cutoff,model_id=None if profile is None else profile['model_sha256'],
        operationally_selected=False,automatic_actuation=False)
    def finish(**details):
        result={**body,**details}
        return {**result,'report_id':identity(result)}
    if clock(marker['available_at']) > start or not marker['available_while_fresh']:
        return finish(status='forecast_unavailable_before_day')
    if candidate['status']!='conditional' or profile is None or profile['status']!='projected':
        return finish(status='load_forecast_unavailable')
    if (profile['origin']!=candidate['origin'] or profile['horizon_hours']!=len(profile['trajectory'])
            or not 1<=len(profile['trajectory'])<=72
            or profile['forecast_sha256']!=identity({k:v for k,v in profile.items() if k!='forecast_sha256'})):
        raise ValueError('original identified load profile required')
    inputs = receipt['inputs']
    epoch = _load_epoch(inputs['state']['snapshot']['fields'], inputs['load_source'])
    body['issue_ac_epoch'] = epoch
    rows = [(clock(at),raw) for at,raw in observed['rows']]
    epochs = set()
    for at, raw in rows:
        record = None if raw is None else parse_ac_evidence(raw,at)
        if record is not None:
            epochs.add(record.stream_epoch)
    if epoch is None or epochs!={epoch}:
        return finish(status='meter_epoch_unavailable_or_changed')
    try:
        intervals = build_power_intervals(rows,'inverter.ac_output_w',start,end,
            cutover=clock(observed['query_start']),parser=parse_ac_evidence,bounds=BOUNDS)
    except PowerSequenceError:
        return finish(status='ambiguous_meter_sequence')
    return finish(**_compare_intervals(profile,intervals,start,end))
