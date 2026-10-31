"""Identified products, closed lineage and scoped availability."""
from .codec import canonical,identity,loads
from .state_fields import clock,DIGEST
from math import isfinite
PRODUCT_KEYS=set('schema product_id target entity_id physical_scope unit temporal_kind origin computed_at available_at valid_until horizon_end input_snapshot_id scenario_id parent_ids model_id feature_set_id configuration_id quality reason intervals uncertainty initial_value'.split())
BUNDLE_KEYS=set('schema bundle_id input_snapshot_id selection_id scenario_id origin computed_at available_at valid_until products component_status'.split())
def seal_product(value):
    p={**value,'schema':'earthship-forecast-product/v1'};p['product_id']=identity(p);validate_product(p);return loads(canonical(p))
def validate_product(p):
    if set(p)!=PRODUCT_KEYS or p['schema']!='earthship-forecast-product/v1' or identity({k:v for k,v in p.items() if k!='product_id'})!=p['product_id']:raise ValueError('closed identified product required')
    for key in ('input_snapshot_id','feature_set_id','configuration_id'):
        if not DIGEST.fullmatch(p[key]):raise ValueError('product dependency identity required')
    if not clock(p['origin'])<=clock(p['computed_at'])<=clock(p['available_at'])<clock(p['valid_until']) or clock(p['horizon_end'])<=clock(p['origin']):raise ValueError('product clocks inconsistent')
    if p['quality'] not in ('conditional','qualified','unavailable') or (p['quality']=='unavailable')!=(p['reason'] is not None):raise ValueError('explicit product availability required')
    if not isinstance(p['parent_ids'],list) or len(p['parent_ids'])>64 or any(not DIGEST.fullmatch(x) for x in p['parent_ids']):raise ValueError('bounded parent identities required')
    if p['temporal_kind'] not in ('point','interval_total','interval_mean'):raise ValueError('native temporal semantics required')
    if p['initial_value'] is not None and (type(p['initial_value']) not in (int,float) or not isfinite(p['initial_value'])):raise ValueError('finite initial value required')
    if not isinstance(p['intervals'],list) or len(p['intervals'])>576:raise ValueError('bounded native grid required')
    u=p['uncertainty']
    if set(u)!={'qualification','assumptions'} or set(u['assumptions'])-{'nominal_bank_kwh','charge_completion_modeled','bank_epoch_id'}:raise ValueError('closed bounded product assumptions required')
    if 'nominal_bank_kwh' in u['assumptions'] and (type(u['assumptions']['nominal_bank_kwh']) not in (int,float) or not 0<u['assumptions']['nominal_bank_kwh']<=10000):raise ValueError('declared nominal bank required')
    previous=None
    for row in p['intervals']:
        if set(row)!={'start','end','value'} or not clock(row['start'])<clock(row['end']) or previous is not None and clock(row['start'])!=previous:raise ValueError('contiguous explicit intervals required')
        if clock(row['start'])<clock(p['origin']) or clock(row['end'])>clock(p['horizon_end']):raise ValueError('interval outside product horizon')
        if type(row['value']) not in (int,float) or not isfinite(row['value']):raise ValueError('finite interval value required')
        previous=clock(row['end'])
    return p

def seal_bundle(value):
    b={**value,'schema':'earthship-forecast-bundle/v2' if 'weather' in value else 'earthship-forecast-bundle/v1'};b['bundle_id']=identity(b);validate_forecast_bundle(b);return loads(canonical(b))
def validate_forecast_bundle(b):
    version=b.get('schema') if isinstance(b,dict) else None
    expected=BUNDLE_KEYS|{'weather'} if version=='earthship-forecast-bundle/v2' else BUNDLE_KEYS
    if not isinstance(b,dict) or set(b)!=expected or version not in ('earthship-forecast-bundle/v1','earthship-forecast-bundle/v2') or identity({k:v for k,v in b.items() if k!='bundle_id'})!=b['bundle_id']:raise ValueError('closed identified bundle required')
    if not DIGEST.fullmatch(b['input_snapshot_id']) or not DIGEST.fullmatch(b['selection_id']):raise ValueError('bundle parent identity required')
    if not clock(b['origin'])<=clock(b['computed_at'])<=clock(b['available_at'])<clock(b['valid_until']):raise ValueError('bundle clocks inconsistent')
    if not isinstance(b['products'],list) or len(b['products'])>64:raise ValueError('bounded products required')
    if version=='earthship-forecast-bundle/v2':
        from .weather_view import validate_weather_view
        weather=validate_weather_view(b['weather'])
        if (any(weather[k]!=b[k] for k in ('input_snapshot_id','scenario_id','origin')) or
                clock(weather['computed_at'])>clock(b['computed_at']) or clock(weather['available_at'])>clock(b['available_at']) or
                clock(weather['valid_until'])>clock(b['valid_until'])):raise ValueError('mixed selected weather bundle context')
    keys=set()
    for p in b['products']:
        validate_product(p);key=(p['target'],p['entity_id'],p['physical_scope'],p['unit'],p['scenario_id'])
        if key in keys or p['input_snapshot_id']!=b['input_snapshot_id'] or p['scenario_id']!=b['scenario_id'] or p['origin']!=b['origin']:raise ValueError('duplicate semantic selection or mixed parent')
        keys.add(key)
    pv=next((p for p in b['products'] if p['target']=='potential_pv'),None)
    remaining=next((p for p in b['products'] if p['target']=='remaining_day_potential_pv'),None)
    if remaining is not None:
        from .forecast_views import remaining_local_day_intervals
        if pv is None or remaining['parent_ids']!=[pv['product_id']]:raise ValueError('remaining-day parent differs')
        expected=remaining_local_day_intervals(pv['intervals'],origin=pv['origin'],timezone='America/Denver',distribution='uniform_within_native_step')
        if expected is None or canonical(expected)!=canonical(remaining['intervals']):raise ValueError('remaining-day energy differs from selected intervals')
    return b
