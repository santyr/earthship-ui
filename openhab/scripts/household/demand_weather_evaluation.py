"""Join matched AC outcomes to a single weather point in the same published forecast.

The cloud and daylight values describe an as-issued point within a target hour.
They do not measure behavior, establish action effects or classify a whole day.
"""
from datetime import timedelta
from math import fsum

from .codec import identity
from .shared_energy_retention import _check_score_custody
from .shared_energy_schedule import read_score
from .state_confirmation import read_confirmed_state
from .state_fields import clock


def _target_weather(state, confirmed, start, end):
    bundle = state['forecast']
    weather = bundle.get('weather')
    result = dict(weather_id=None, at=None, cloud_pct=None, daylight=None, profile=None)
    if weather is None or not bundle['component_status'].get('weather_detail',{}).get('available'):
        return {**result, 'status':'unavailable'}
    result['weather_id'] = weather['weather_id']
    if not clock(weather['available_at']) <= confirmed < clock(weather['valid_until']):
        return {**result, 'status':'unavailable_at_confirmation'}
    points = [point for day in weather['detail']['days'] for point in day['hours']
              if start < clock(point['at']) <= end]
    if not points:
        return {**result, 'status':'outside_original_weather_coverage'}
    if len(points) != 1:
        raise ValueError('unique original weather point within demand target required')
    point = points[0]
    return dict(weather_id=weather['weather_id'], at=point['at'], cloud_pct=point['cloudPct'],
        daylight=point['isDay'], profile=point.get('forecastProfile','extended'), status='original_point')


def _issued_load_context(store, bundle, source):
    from .forecast_originals import read_original
    from .weather_originals import retained_input_reads
    with retained_input_reads():
        original = read_original(store, bundle)
    if original['preparation_id'] != source['preparation_id']:
        raise ValueError('original demand preparation required')
    initial = original['energy']['storage_initial_conditions']
    value = initial['current_load_w'] if initial['current_load_reason'] is None else None
    reading = original['energy_snapshot']['domains']['energy']['estimated_load_w']
    ref = reading['evidence']
    if any(r['current_load_w'] != value for r in source['origin']['by_horizon'].values()):
        raise ValueError('selected original inverter load differs from outcome origin')
    if value is not None and (value != reading['value'] or reading['unit'] != 'W' or ref is None or
            ref['quality'] != 'qualified' or ref['source_identity'] != 'Inverter_AC_Evidence_JSON:inverter.ac_output_w' or
            not clock(ref['observed_at']) <= clock(ref['available_at']) <= clock(bundle['origin']) < clock(ref['valid_until'])):
        raise ValueError('original inverter load evidence and issue clocks required')
    return dict(inverter_ac_w=value, reason=initial['current_load_reason'],
        evidence=None if ref is None else {k:ref[k] for k in
            ('source_identity', 'source_epoch', 'digest', 'observed_at', 'available_at', 'valid_until')})


def read_demand_weather_targets(outcomes, shared_store, index_row, *, cutoff, guard, energy_context=False):
    """Read one immutable indexed score and its confirmed root for all four leads."""
    score = read_score(outcomes,index_row)
    source = score['inputs']['forecast_origin']
    marker,state = read_confirmed_state(shared_store, source['state_id'], guard=guard)
    _check_score_custody(source,marker,state,issued_at=index_row['issued_at'])
    assessed = clock(score['inputs']['assessed_at'])
    confirmed = clock(marker['confirmed_at'])
    if assessed > clock(cutoff) or confirmed > assessed:
        raise ValueError('mature original shared demand assessment required')
    if energy_context:
        from .forecast_views import select_bundle_product
        from .state_calendar_pv import pv_window
        issued_load = _issued_load_context(shared_store, state['forecast'], source)
        guard()
        pv = select_bundle_product(state['forecast'], target='potential_pv', now=marker['confirmed_at'],
                                   applicability=state['applicability'])
    rows = []
    for lead in (1,6,12,24):
        guard()
        hour = score['output']['by_horizon'][str(lead)]
        start,end = clock(hour['window_start']),clock(hour['target_at'])
        if end != clock(index_row['issued_at'])+timedelta(hours=lead) or end-start != timedelta(hours=1):
            raise ValueError('same original hourly load target required')
        load = hour['load']
        row = dict(horizon_hours=lead,start=start.isoformat(),end=end.isoformat(),
            status=load['status'],coverage=load['coverage'],covered_seconds=load['covered_seconds'],
            confirmed_by_window_start=confirmed<=start,
            weather=_target_weather(state,confirmed,start,end),
            ac_stream_epochs=[],actual_known_ac_kwh=None,selected_prediction_kwh=None,error_kwh=None)
        if energy_context:
            _, kwh, complete = pv_window(pv, start, end)
            row['as_issued_energy'] = dict(
                input_snapshot_id=source['input_snapshot_id'], preparation_id=source['preparation_id'],
                pv_product_id=None if pv is None else pv['product_id'],
                pv_available_at=None if pv is None else pv['available_at'],
                pv_valid_until=None if pv is None else pv['valid_until'],
                array_dc_potential_kwh=kwh if complete else None,
                pv_status='available' if complete else 'unavailable' if pv is None else 'incomplete_window',
                pv_distribution='uniform_within_native_step')
        if load['status']=='scored':
            if assessed < end+timedelta(minutes=5):
                raise ValueError('original shared load result is not mature')
            from earthship_energy.ac_evidence import parse_ac_evidence
            hour_source = score['inputs']['hour_sources'][str(lead)]
            epochs = set()
            for at, raw in hour_source['rows']:
                receipt = None if raw is None else parse_ac_evidence(raw, clock(at))
                if receipt is not None:
                    epochs.add(receipt.stream_epoch)
            row['ac_stream_epochs'] = sorted(epochs)
            row['hour_source_sha256'] = hour_source['source_sha256']
            row.update(actual_known_ac_kwh=load['actual_known_ac_kwh'],
                selected_prediction_kwh=load['predictions_kwh']['learned_ac'],
                error_kwh=load['errors_kwh']['learned_ac'])
        rows.append(row)
    report=dict(schema='earthship-as-issued-demand-weather-targets/v1',
        origin_id=source['origin_id'],state_id=state['state_id'],bundle_id=source['bundle_id'],
        forecast_cohort_id=index_row['cohort_id'],load_model_id=source['origin']['load_model_sha256'],
        score_file_sha256=index_row['score_file_sha256'],score_receipt_sha256=score['receipt_sha256'],
        confirmation_id=marker['confirmation_id'],confirmed_at=marker['confirmed_at'],
        issued_at=index_row['issued_at'],assessed_at=score['inputs']['assessed_at'],rows=rows,
        behavior='unknown',action_effect_qualified=False,automatic_actuation=False)
    if energy_context:
        report['schema'] = 'earthship-as-issued-demand-weather-targets/v2'
        report['original_load'] = issued_load
    return {**report,'report_id':identity(report)}


def summarize_weather_targets(origins):
    """Keep forecast leads and publication timing separate; coverage includes unscored targets."""
    groups = {}
    for origin in origins:
        for row in origin['rows']:
            weather = row['weather']
            light = {True:'day',False:'night',None:'unknown'}[weather['daylight']]
            pct = weather['cloud_pct']
            if pct is None:
                cloud = 'unknown'
            elif pct < 25:
                cloud = 'under_25_pct'
            elif pct < 75:
                cloud = '25_to_under_75_pct'
            else:
                cloud = 'at_least_75_pct'
            key = (row['horizon_hours'],row['confirmed_by_window_start'],light,cloud,origin['forecast_cohort_id'],tuple(row['ac_stream_epochs']))
            groups.setdefault(key,[]).append((origin,row))
    summaries = []
    for (h,prospective,light,cloud,cohort,epochs), pairs in sorted(groups.items()):
        matched = [(o,r) for o,r in pairs if r['status']=='scored']
        errors = [r['error_kwh'] for _,r in matched]
        summaries.append(dict(horizon_hours=h, confirmed_by_window_start=prospective, daylight=light,
            forecast_cloud=cloud, target_count=len(pairs), scored_count=len(errors),
            error_coverage=len(errors)/len(pairs), forecast_cohort_id=cohort, ac_stream_epochs=list(epochs),
            mae_kwh=fsum(map(abs,errors))/len(errors) if errors else None,
            bias_kwh=fsum(errors)/len(errors) if errors else None))
    return summaries
