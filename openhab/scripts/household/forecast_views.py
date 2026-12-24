"""Interval-preserving summaries; no source/model selection or resampling guesses."""
from sys import float_info
from math import fsum,isfinite
from zoneinfo import ZoneInfo
from .state_fields import clock

def _energy(row):
    value = row.get('value')
    if type(value) not in (int, float) or not abs(value) <= float_info.max:
        raise ValueError('finite native interval energy required')
    return value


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
        if x>=y:raise ValueError('positive native interval required')
        if y<=a or x>=b:continue
        if x!=previous or x<a or y>b:raise ValueError('complete native interval coverage required')
        rows.append(_energy(row));previous=y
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
        value = _energy(row) * (end-a).total_seconds() / (b-a).total_seconds()
        if not isfinite(value):
            raise ValueError('nonfinite clipped interval energy')
        selected.append({'start':a.isoformat(),'end':end.isoformat(),'value':value})
    return selected

def select_state_product(state,*,target,now):
    """Backend read projection with the same applicability/expiry as the UI."""
    from .state_contracts import validate_household_state
    s=validate_household_state(state,now=now);b=s['forecast']
    if s['applicability'].get('products',{}).get(target,{}).get('available') is False:return None
    if b is None or clock(now)>=clock(b['valid_until']):return None
    products=[p for p in b['products'] if p['target']==target]
    if len(products)!=1:return None
    p=products[0]
    return p if p['quality']!='unavailable' and clock(now)<clock(p['valid_until']) else None
