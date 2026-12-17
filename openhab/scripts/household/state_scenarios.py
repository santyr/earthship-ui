"""Read a selected baseline comparison; no inference or physical-action effect.

This is the baseline adapter for coordinated advice, not an alternate thermal
producer. Counterfactual schedules still require qualified coupled model adapters.
"""
from math import isfinite
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
from .codec import identity
from .state_fields import clock,DIGEST
from .forecast_contracts import validate_forecast_bundle


def retained_thermal_baseline(*,snapshot,forecast_bundle,policy,now,forecast_snapshot=None):
    validate_forecast_bundle(forecast_bundle)
    bundle=forecast_bundle;t=clock(now)
    result=dict(schema='earthship-retained-thermal-baseline/v1',status='unavailable',reason=None,
        scenario_id='baseline',input_snapshot_id=bundle['input_snapshot_id'],bundle_id=bundle['bundle_id'],
        product_id=None,thermal_preference_source_ref=None,available_at=None,valid_until=bundle['valid_until'],
        minimum_f=None,maximum_f=None,minimum_at=None,maximum_at=None,suggestions=[],actions=[],
        action_effects_qualified=False,automatic_actuation=False)
    def unavailable(reason):
        body={**result,'reason':reason};return {**body,'comparison_id':identity(body)}
    if bundle['scenario_id']!='baseline':return unavailable('selected_scenario_not_baseline')
    if forecast_snapshot is None:
        if snapshot['snapshot_id']!=bundle['input_snapshot_id']:return unavailable('current_snapshot_differs_from_forecast')
    else:
        from .state_fields import restore_shared_snapshot
        restore_shared_snapshot(forecast_snapshot);restore_shared_snapshot(snapshot)
        result.update(schema='earthship-retained-thermal-baseline/v2',current_snapshot_id=snapshot['snapshot_id'])
        if forecast_snapshot['snapshot_id']!=bundle['input_snapshot_id']:
            return unavailable('original_forecast_snapshot_differs')
        if (clock(forecast_snapshot['known_at'])>clock(bundle['origin']) or
                clock(snapshot['as_of'])<clock(forecast_snapshot['as_of']) or
                clock(snapshot['known_at'])<clock(forecast_snapshot['known_at'])):
            return unavailable('original_forecast_snapshot_clock_differs')
        if any(snapshot[k]!=forecast_snapshot[k] for k in ('code_revision','config_revision')):
            return unavailable('thermal_forecast_configuration_changed')
        for key in ('thermal/hallway/air_temperature/sensor_location','thermal/mass_proxy/temperature/sensor_location',
                    'weather/outdoor/air_temperature/sensor_location'):
            old=forecast_snapshot['fields'].get(key);current=snapshot['fields'].get(key)
            if old is not None and current is not None and any(current.get(k) is not None and old.get(k)!=current[k]
                    for k in ('source_id','source_epoch','hardware_epoch','mapping_epoch','transform_version')):
                return unavailable('thermal_forecast_sensor_identity_changed')
    if not clock(bundle['available_at'])<=t<clock(bundle['valid_until']):return unavailable('selected_bundle_unavailable')
    pref=policy.get('existing_thermal_preferences')
    if (not isinstance(pref,dict) or pref.get('enabled') is not True or
        pref.get('authority')!='existing_human_thermal_comparison_only' or pref.get('automatic_actuation') is not False or
        pref.get('source_schema')!='earthship-provisional-advice-preferences/v1' or
        not isinstance(pref.get('source_ref'),str) or not DIGEST.fullmatch(pref['source_ref'])):
        return unavailable('thermal_comparison_not_approved')
    comfort=pref.get('comfort_f',{})
    preference_ref=pref['source_ref'];preference_until=None
    # An approved shared comfort policy supersedes provisional limits; the
    # existing thermal opt-in still supplies this adapter's timezone/context.
    if policy.get('comfort_f') is not None:
        if (not isinstance(policy.get('policy_id'),str) or not DIGEST.fullmatch(policy['policy_id']) or
            not isinstance(policy.get('valid_until'),str)):
            return unavailable('shared_thermal_policy_invalid')
        preference_until=clock(policy['valid_until'])
        if t>=preference_until:return unavailable('shared_thermal_policy_expired')
        if policy.get('approved') is not True:return unavailable('shared_thermal_policy_pending')
        comfort=policy['comfort_f'];preference_ref=policy['policy_id']

    if (not isinstance(comfort,dict) or set(comfort)!={'low','high'} or
        any(type(v) not in (int,float) or not isfinite(v) for v in comfort.values()) or
        not -40<=comfort['low']<comfort['high']<=140):return unavailable('thermal_preferences_invalid')
    try:
        zone=ZoneInfo(pref['timezone']);preference_at=clock(pref['available_at'])
    except (KeyError,TypeError,ValueError,ZoneInfoNotFoundError):return unavailable('thermal_preferences_invalid')
    if preference_at>t:return unavailable('thermal_preferences_future')
    product=next((p for p in bundle['products'] if p['target']=='air_temperature' and
        p['entity_id']=='hallway' and p['unit']=='degF' and p['physical_scope']=='model_state' and p['temporal_kind']=='point'),None)
    if product is None or product['quality'] not in ('conditional','qualified'):
        return unavailable('selected_thermal_product_unavailable')
    if not clock(product['available_at'])<=t<clock(product['valid_until']):return unavailable('selected_thermal_product_expired')
    rows=[r for r in product['intervals'] if clock(r['end'])>t]
    if (not rows or clock(rows[0]['start'])>t or clock(rows[-1]['end'])!=clock(product['horizon_end']) or
        any(r['value'] is None for r in rows)):return unavailable('selected_thermal_trajectory_incomplete')
    low=min(rows,key=lambda r:r['value']);high=max(rows,key=lambda r:r['value'])
    cold=next((r for r in rows if r['value']<comfort['low']),None)
    hot=next((r for r in rows if r['value']>comfort['high']),None)
    stamp=lambda at:clock(at).astimezone(zone).strftime('%a %-I:%M %p %Z')
    crossings=sorted([(r,word,limit) for r,word,limit in ((cold,'below',comfort['low']),(hot,'above',comfort['high'])) if r is not None],key=lambda r:clock(r[0]['end']))
    if crossings:
        text='Plan for forecast hallway temperatures '+ '; then '.join(f'{word} {limit:g}°F around {stamp(r["end"])}' for r,word,limit in crossings)+'.'
    else:text=f'Keep the current plan; hourly hallway forecast stays within {comfort["low"]:g}–{comfort["high"]:g}°F.'
    body={**result,'status':'available','reason':'retained_baseline_comfort_comparison',
        'product_id':product['product_id'],'thermal_preference_source_ref':preference_ref,
        'available_at':max(clock(bundle['available_at']),clock(product['available_at']),preference_at).isoformat(),
        'valid_until':min(clock(bundle['valid_until']),clock(product['valid_until']),preference_until or clock(bundle['valid_until'])).isoformat(),
        'minimum_f':low['value'],'maximum_f':high['value'],'minimum_at':low['end'],'maximum_at':high['end'],
        'suggestions':[{'text':text,'domains':['thermal']}]}
    return {**body,'comparison_id':identity(body)}
