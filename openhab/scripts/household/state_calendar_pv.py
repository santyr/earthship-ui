"""Calendar view of selected PV intervals; no acquisition or numerical inference."""
from datetime import datetime,time,timedelta
from math import fsum
from zoneinfo import ZoneInfo
from .codec import identity
from .state_fields import clock
from .state_contracts import validate_household_state
from .forecast_views import select_bundle_product


def pv_window(selected, start, end):
    """Clip a validated selected array PV product using uniform within-step energy."""
    slices = []
    if selected is not None:
        if (selected['target'], selected['entity_id'], selected['physical_scope'], selected['unit'],
                selected['temporal_kind']) != ('potential_pv', 'pv_array', 'array_dc', 'kWh', 'interval_total'):
            raise ValueError('selected array DC interval energy required')
        for interval in selected['intervals']:
            a, z = clock(interval['start']), clock(interval['end'])
            left, right = max(a, start), min(z, end)
            if left >= right:
                continue
            if interval['value'] < 0:
                raise ValueError('nonnegative selected PV energy required')
            value = interval['value'] * (right-left).total_seconds() / (z-a).total_seconds()
            slices.append(dict(start=left.isoformat(), end=right.isoformat(), value=value))
    # The validated product has contiguous intervals.
    complete = bool(slices) and clock(slices[0]['start']) == start and clock(slices[-1]['end']) == end
    supported = fsum(row['value'] for row in slices) if slices else None
    return slices, supported, complete


def calendar_pv_projection(state,*,now,days=10,timezone='America/Denver',distribution):
    if type(days) is not int or not 1<=days<=10 or timezone!='America/Denver':
        raise ValueError('bounded household calendar required')
    if distribution!='uniform_within_native_step':
        raise ValueError('declared native PV step distribution required')
    s=validate_household_state(state,now=now);b=s['forecast']
    selected=select_bundle_product(b, target='potential_pv', now=now, applicability=s['applicability'])
    candidates=[] if b is None else [p for p in b['products'] if p['target']=='potential_pv']
    p=candidates[0] if len(candidates)==1 else None
    if p is not None and (p['entity_id']!='pv_array' or p['physical_scope']!='array_dc' or p['unit']!='kWh' or p['temporal_kind']!='interval_total'):
        raise ValueError('selected array DC interval energy required')
    origin=None if b is None else clock(b['origin']);zone=ZoneInfo(timezone);rows=[]
    if origin is not None:
        for offset in range(days):
            date=origin.astimezone(zone).date()+timedelta(days=offset)
            start=datetime.combine(date,time.min,tzinfo=zone).astimezone(origin.tzinfo)
            end=datetime.combine(date+timedelta(days=1),time.min,tzinfo=zone).astimezone(origin.tzinfo)
            requested=max(start,origin)
            slices,supported,complete = pv_window(selected,requested,end)
            rows.append(dict(date=date.isoformat(),day_start=start.isoformat(),day_end=end.isoformat(),day_seconds=int((end-start).total_seconds()),
                from_at=requested.isoformat(),through_at=end.isoformat(),scope='remaining' if requested>start else 'full_day',
                status='available' if complete else 'unavailable',reason=None if complete else 'selected_product_unavailable_or_expired' if selected is None else 'incomplete_selected_interval_coverage',
                potential_kwh=supported if complete else None,covered_kwh=supported,covered_intervals=slices))
    result=dict(schema='earthship-selected-calendar-pv/v1',state_id=s['state_id'],snapshot_id=s['snapshot']['snapshot_id'],
        input_snapshot_id=None if b is None else b['input_snapshot_id'],bundle_id=None if b is None else b['bundle_id'],scenario_id=None if b is None else b['scenario_id'],
        product_id=None if p is None else p['product_id'],issued_at=None if b is None else b['origin'],
        valid_until=None if p is None else min((b['valid_until'],p['valid_until']),key=clock),evaluated_at=now,
        timezone=timezone,energy_domain='array_dc_potential',unit='kWh',distribution=distribution,
        selected_horizon_end=None if p is None else p['horizon_end'],days=rows,automatic_actuation=False)
    result['projection_id']=identity(result)
    return result
