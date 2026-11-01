"""Compact identified analytics projection of one committed state. No inference.

The canonical projection string survives JSONB/HTTP number formatting unchanged.
Publication clocks identify this view; forecast origin/expiry remain separate.
"""
from datetime import datetime, time, timedelta, timezone
from math import isfinite
from zoneinfo import ZoneInfo
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST

SCHEMA='earthship-shared-analytics-projection/v1'
MAX_BYTES=8192
FIELDS=set('schema projection_id state_id snapshot_id bundle_id scenario_id published_at issued_at valid_until timezone weather pv storage thermal automatic_actuation'.split())
POINT_FIELDS=set('product_id entity_id physical_scope unit valid_until quality minimum minimum_at maximum maximum_at'.split())
POINT_SCOPES={'storage':{('battery_bank','nominal_storage','percent')},
              'thermal':{('hallway','model_state','degF'),('home','thermal_model','degF')}}
DAY_FIELDS=set('date day_start day_end day_seconds from_at through_at scope status reason potential_kwh'.split())


def analytics_projection(state):
    from .state_contracts import validate_household_state
    from .forecast_views import select_state_product
    from .state_calendar_pv import calendar_pv_projection
    s=validate_household_state(state,now=state['published_at']);b=s['forecast'];at=s['published_at']
    def point(target,name):
        p=select_state_product(s,target=target,now=at)
        if p is None:return None
        if (p['entity_id'],p['physical_scope'],p['unit']) not in POINT_SCOPES[name] or p['temporal_kind']!='point':
            raise ValueError('identified analytics point scope differs')
        rows=[dict(value=p['initial_value'],at=p['origin'])] if p['initial_value'] is not None else []
        rows.extend(dict(value=r['value'],at=r['end']) for r in p['intervals'])
        if not rows:return None
        low=min(rows,key=lambda r:r['value']);high=max(rows,key=lambda r:r['value'])
        return dict(product_id=p['product_id'],entity_id=p['entity_id'],physical_scope=p['physical_scope'],unit=p['unit'],valid_until=p['valid_until'],quality=p['quality'],
                    minimum=low['value'],minimum_at=low['at'],maximum=high['value'],maximum_at=high['at'])
    pv=select_state_product(s,target='potential_pv',now=at);calendar=None
    if pv is not None:
        c=calendar_pv_projection(s,now=at,days=2,distribution='uniform_within_native_step')
        calendar=dict(product_id=pv['product_id'],valid_until=c['valid_until'],quality=pv['quality'],
                      distribution=c['distribution'],days=[{k:r[k] for k in DAY_FIELDS} for r in c['days']])
    weather=None if b is None else b.get('weather')
    if weather is not None and clock(at)>=clock(weather['valid_until']):weather=None
    value=dict(schema=SCHEMA,state_id=s['state_id'],snapshot_id=s['snapshot']['snapshot_id'],
        bundle_id=None if b is None else b['bundle_id'],scenario_id=None if b is None else b['scenario_id'],
        published_at=at,issued_at=None if b is None else b['origin'],valid_until=None if b is None else b['valid_until'],
        timezone='America/Denver',weather=None if weather is None else dict(weather_id=weather['weather_id'],valid_until=weather['valid_until']),
        pv=calendar,storage=point('reported_soc','storage'),
        thermal=point('air_temperature','thermal'),automatic_actuation=False)
    value['projection_id']=identity(value)
    read_analytics_projection(canonical(value),now=at)
    return value


def read_analytics_projection(raw,*,now):
    """Validate as issued and evaluate availability without rewriting originals."""
    if not isinstance(raw,(str,bytes)) or len(raw.encode() if isinstance(raw,str) else raw)>MAX_BYTES:
        raise ValueError('bounded shared analytics projection required')
    p=loads(raw);at=clock(now)
    if (set(p)!=FIELDS or p['schema']!=SCHEMA or p['automatic_actuation'] is not False or
            p['timezone']!='America/Denver' or identity({k:v for k,v in p.items() if k!='projection_id'})!=p['projection_id']):
        raise ValueError('identified shared analytics projection required')
    def pin(value):
        if not isinstance(value,str) or not DIGEST.fullmatch(value):raise ValueError('original analytics parent identity required')
    for k in ['state_id','snapshot_id','projection_id']:pin(p[k])
    published=clock(p['published_at'])
    if published>at:raise ValueError('future shared publication unavailable')
    if p['bundle_id'] is None:
        if any(p[k] is not None for k in ['scenario_id','issued_at','valid_until','weather','pv','storage','thermal']):
            raise ValueError('missing bundle has no forecast values')
        origin=until=None
    else:
        pin(p['bundle_id']);origin=clock(p['issued_at']);until=clock(p['valid_until'])
        if (not isinstance(p['scenario_id'],str) or not 1<=len(p['scenario_id'])<=64 or
                origin>published or until<=origin):raise ValueError('original bundle clocks/scope required')
    availability={}
    for name in ['weather','pv','storage','thermal']:
        row=p[name];availability[name]=False
        if row is None:continue
        if name=='weather':
            if set(row)!={'weather_id','valid_until'}:raise ValueError('closed selected weather reference required')
            pin(row['weather_id'])
        else:
            if set(row)!=(set('product_id valid_until quality distribution days'.split()) if name=='pv' else POINT_FIELDS):
                raise ValueError('closed selected analytics product required')
            pin(row['product_id'])
            if row['quality'] not in ('conditional','qualified'):raise ValueError('available product quality required')
        expiry=clock(row['valid_until'])
        if origin is None or expiry<=origin or expiry>until:raise ValueError('product cannot renew bundle expiry')
        availability[name]=at<min(until,expiry)
        if name=='weather':continue
        if name=='pv':
            if row['distribution']!='uniform_within_native_step' or not isinstance(row['days'],list) or len(row['days'])!=2:
                raise ValueError('bounded native calendar projection required')
            for offset,day in enumerate(row['days']):
                if set(day)!=DAY_FIELDS:raise ValueError('closed analytics calendar day required')
                date=origin.astimezone(ZoneInfo(p['timezone'])).date()+timedelta(days=offset)
                start=datetime.combine(date,time.min,tzinfo=ZoneInfo(p['timezone'])).astimezone(timezone.utc)
                end=datetime.combine(date+timedelta(days=1),time.min,tzinfo=ZoneInfo(p['timezone'])).astimezone(timezone.utc)
                requested=max(start,origin)
                if (day['date']!=date.isoformat() or clock(day['day_start'])!=start or clock(day['day_end'])!=end
                        or type(day['day_seconds']) is not int or day['day_seconds']!=(end-start).total_seconds()
                        or clock(day['from_at'])!=requested or clock(day['through_at'])!=end
                        or day['scope']!=('remaining' if requested>start else 'full_day')):
                    raise ValueError('original local-day bounds required')
                if day['status']=='available':
                    if day['reason'] is not None or type(day['potential_kwh']) not in (int,float) or not isfinite(day['potential_kwh']) or day['potential_kwh']<0:
                        raise ValueError('available PV total required')
                elif day['status']!='unavailable' or day['potential_kwh'] is not None or not isinstance(day['reason'],str) or not 1<=len(day['reason'])<=96:
                    raise ValueError('missing PV coverage is not zero')
        else:
            if (row['entity_id'],row['physical_scope'],row['unit']) not in POINT_SCOPES[name]:
                raise ValueError('original point entity/scope/unit required')
            for k in ['minimum','maximum']:
                v=row[k]
                if type(v) not in (int,float) or not isfinite(v) or not (0<=v<=100 if name=='storage' else -100<=v<=200):
                    raise ValueError('bounded selected point summary required')
                if clock(row[k+'_at'])<origin:raise ValueError('point summary precedes original issue')
            if row['minimum']>row['maximum']:raise ValueError('ordered point summary required')
    return dict(projection=p,available=until is not None and at<until,components=availability,automatic_actuation=False)
