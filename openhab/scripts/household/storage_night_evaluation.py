"""Match an as-issued nominal storage profile to qualified overnight BMS observations."""
from earthship_energy.bms_evidence import build_soc_intervals, soc_at

from .codec import identity, loads
from .energy_outcome_sources import _bank, replay_night_source
from .forecast_views import select_bundle_product
from .shared_energy_retention import _check_score_custody
from .shared_energy_schedule import read_score
from .state_confirmation import read_confirmed_state
from .state_fields import clock


def _compare_grid(product, intervals, start, end):
    """Compare sampled minima at identical native forecast times inside [start, end)."""
    points = [(clock(row['end']),row['value']) for row in product['intervals']
              if start <= clock(row['end']) < end]
    if product['initial_value'] is not None and start <= clock(product['origin']) < end:
        points.insert(0,(clock(product['origin']),product['initial_value']))
    if not points or clock(product['origin']) > start or clock(product['intervals'][-1]['end']) < end:
        return dict(status='incomplete_forecast_window')
    low_at, low = min(points,key=lambda row:row[1])
    matched = []
    for at,value in points:
        measured = soc_at(intervals,at)
        if measured is not None:
            matched.append((at,value,measured))
    result=dict(forecast_point_count=len(points), matched_point_count=len(matched),
        forecast_min_pct=low, forecast_min_at=low_at.isoformat())
    if not matched:
        return {**result,'status':'no_matching_forecast_points'}
    predicted=min(matched,key=lambda row:row[1])
    actual=min(matched,key=lambda row:row[2])
    return dict(**result,status='matched',matched_forecast_min_pct=predicted[1],
        matched_forecast_min_at=predicted[0].isoformat(),matched_meter_min_pct=actual[2],
        matched_meter_min_at=actual[0].isoformat(),matched_min_error_pp=predicted[1]-actual[2],
        final_matched_at=matched[-1][0].isoformat(),final_matched_meter_pct=matched[-1][2])


def evaluate_shared_night(shared_store, outcomes, ref, packet, *, guard):
    assessment=replay_night_source(packet)
    score=read_score(outcomes,ref)
    source=score['inputs']['forecast_origin']
    marker,state=read_confirmed_state(shared_store,source['state_id'],guard=guard)
    _check_score_custody(source,marker,state,issued_at=ref['issued_at'])
    cohort=source['origin']['cohort']
    start,end=clock(assessment['window_start']),clock(assessment['window_end'])
    body=dict(schema='earthship-selected-storage-night/v1',state_id=state['state_id'],bundle_id=source['bundle_id'],
        cohort_id=ref['cohort_id'],confirmation_id=marker['confirmation_id'],confirmed_at=marker['confirmed_at'],
        origin=ref['issued_at'],score_receipt_sha256=score['receipt_sha256'],source_sha256=packet['source_sha256'],
        window_start=assessment['window_start'],window_end=assessment['window_end'],prediction_day=packet['prediction_day'],
        assessed_at=packet['assessed_at'],meter_epoch=packet['expected_stream_epoch'],
        bank_epoch=packet['expected_bank_epoch'],bms_coverage=assessment['coverage'],automatic_actuation=False)
    def finish(**output):
        result={**body,**output}
        return {**result,'report_id':identity(result)}
    if clock(marker['confirmed_at'])>start:
        return finish(status='confirmed_after_window_start')
    if assessment['status']!='measured':
        return finish(status='insufficient_meter_evidence',reason=assessment['reason'])
    bank=next(r for r in loads(packet['bank_config_raw'])['epochs'] if r['id']==packet['expected_bank_epoch'])
    if (cohort['physical_bank_epoch']!=bank['id'] or cohort['nominal_bank_kwh']!=bank['nominal_usable_kwh']
            or cohort['source_epoch']!=packet['expected_stream_epoch']):
        return finish(status='bank_or_meter_cohort_changed')
    product=select_bundle_product(state['forecast'],target='reported_soc',now=marker['confirmed_at'],applicability=state['applicability'])
    if product is None:
        return finish(status='selected_storage_unavailable')
    body['product_id']=product['product_id']
    bank_start,bank_end=_bank(packet['bank_config_raw'],bank['id'])
    intervals=build_soc_intervals([(clock(t),raw if raw is not None else 'null') for t,raw in packet['rows']],
        start,end,epoch_start=bank_start,epoch_end=bank_end)
    measured=min(intervals,key=lambda r:r.soc)
    if measured.soc!=assessment['min_soc_pct']:
        raise ValueError('replayed covered overnight BMS minimum differs')
    body.update(observed_min_pct=measured.soc,first_observed_min_at=measured.start.isoformat())
    grid=_compare_grid(product,intervals,start,end)
    if 'forecast_min_pct' in grid:
        grid['forecast_grid_minus_observed_night_min_pp']=grid['forecast_min_pct']-measured.soc
        hold=product['initial_value']
        grid['hold_minus_observed_night_min_pp']=None if hold is None else hold-measured.soc
    return finish(**grid)
