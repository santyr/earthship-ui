"""Interval-preserving summaries; no source/model selection or resampling guesses."""
from math import fsum,isfinite
from zoneinfo import ZoneInfo
from .state_fields import clock

def summarize_forecast(products,*,scenario_id,start,end,timezone):
    a,b=clock(start),clock(end);ZoneInfo(timezone)
    if a>=b:raise ValueError('positive elapsed interval required')
    selected=[p for p in products if p.get('scenario_id',scenario_id)==scenario_id]
    if len(selected)!=1:raise ValueError('one semantic interval product required')
    p=selected[0]
    if p['temporal_kind']!='interval_total':raise ValueError('explicit interval energy required')
    rows=[];previous=a
    for row in p['intervals']:
        x,y=clock(row['start']),clock(row['end'])
        if y <= x:
            raise ValueError('positive native interval required')
        if y<=a or x>=b:continue
        if x!=previous or x<a or y>b or type(row['value']) not in (int,float) or not isfinite(row['value']):raise ValueError('complete native interval coverage required')
        rows.append(row['value']);previous=y
    if previous!=b:raise ValueError('missing future intervals are not zero')
    return dict(scenario_id=scenario_id,start=start,end=end,timezone=timezone,unit=p['unit'],total=fsum(rows),interval_count=len(rows))

def remaining_local_day_intervals(intervals,*,origin,timezone,distribution):
    """PV kernel steps are constant interval power, so boundary energy is exact.

    Other products must not borrow this distribution assumption. Require the
    whole remaining local day; a 24-hour issue at a 25-hour DST midnight is partial.
    """
    from datetime import datetime,timedelta,time
    if distribution!='uniform_within_native_step':raise ValueError('declared native step distribution required')
    at=clock(origin);zone=ZoneInfo(timezone);local=at.astimezone(zone)
    midnight=datetime.combine(local.date()+timedelta(days=1),time.min,tzinfo=zone).astimezone(at.tzinfo)
    if not intervals or clock(intervals[0]['start'])!=at or clock(intervals[-1]['end'])<midnight:return None
    selected=[];previous=at
    for row in intervals:
        a,b=clock(row['start']),clock(row['end'])
        if a!=previous or a>=b:raise ValueError('contiguous native energy required')
        previous=b
        if a>=midnight:break
        end=min(b,midnight)
        selected.append({'start':a.isoformat(),'end':end.isoformat(),'value':row['value']*(end-a).total_seconds()/(b-a).total_seconds()})
    return selected

def select_bundle_product(bundle, *, target, now, applicability=None):
    """Read one available semantic product from the retained forecast issue."""
    if applicability is not None and applicability.get('products', {}).get(target, {}).get('available') is False:
        return None
    at = clock(now)
    if not bundle or not bundle['products']:
        return None
    if not clock(bundle['available_at']) <= at < clock(bundle['valid_until']):
        return None
    matches = [p for p in bundle['products'] if p['target'] == target]
    if len(matches) != 1:
        return None
    product = matches[0]
    if target == 'reported_soc' and (
        product['entity_id'], product['physical_scope'], product['unit'], product['temporal_kind']
    ) != ('battery_bank', 'nominal_storage', 'percent', 'point'):
        return None
    if product['quality'] == 'unavailable' or not clock(product['available_at']) <= at < clock(product['valid_until']):
        return None
    return product


def select_state_product(state,*,target,now):
    """Backend read projection with state applicability and original source clocks."""
    from .state_contracts import validate_household_state
    s=validate_household_state(state,now=now)
    return select_bundle_product(s['forecast'], target=target, now=now, applicability=s['applicability'])
