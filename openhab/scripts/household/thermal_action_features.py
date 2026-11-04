"""Observation-only candidate interactions over the shared feature library.

No fitting, forecast selection or action-effect inference. Explicit source
mapping and glazing-plane forcing prevent array PV from becoming indoor heat.
"""
from .codec import identity
from .features import build_features
from .state_history import _validated

UNITS={'air':'degF','mass_proxy':'degF','outdoor':'degF','wind':'m/s',
       'glazing_irradiance':'W/m2','shade_open':'percent','vent_open':'percent','fan_power':'W'}


def build_action_candidate_features(*,snapshot,history_reader,registry,origin,known_at,glazing_scope):
    if glazing_scope!='glazing_plane':raise ValueError('glazing-plane forcing required, not array PV')
    if not isinstance(registry,list) or len(registry)!=len(UNITS):raise ValueError('explicit thermal action feature mapping required')
    by_role={s['feature_id']:s for s in registry}
    if set(by_role)!=set(UNITS):raise ValueError('distinct air/mass and action roles required')
    for role,spec in by_role.items():
        if (spec['unit']!=UNITS[role] or spec['version']!='v2' or spec['transform_id']!='latest/v2'
                or spec['permitted_use']!='predictive' or spec['epoch_policy']!='single'):
            raise ValueError('explicit latest measured candidate feature mapping required')
    if len({s['key'] for s in registry})!=len(registry):raise ValueError('distinct source mappings required')
    originals={}
    def read(**kwargs):
        rows=history_reader(**kwargs)
        if not isinstance(rows,list) or len(rows)>4096:raise ValueError('bounded candidate feature history required')
        for row in rows:
            value,pin,_,kind=_validated(row)
            if kind!='fact':raise ValueError('observed facts required, not action commands')
            if pin in originals and originals[pin]!=value:raise ValueError('original feature fact changed')
            originals[pin]=value
        return rows
    base=build_features(snapshot=snapshot,history_reader=read,feature_specs=registry,origin=origin,known_at=known_at)
    values={};reasons={};epochs={}
    for role,feature in base['values'].items():
        refs=[originals[pin] for pin in feature['source_ids']]
        reason=feature['reason']
        allowed=('measurement','derived_estimate') if role=='glazing_irradiance' else ('measurement',)
        if any(r.get('kind') not in allowed for r in refs):reason='physical_measurement_required'
        value=feature['value']
        if value is not None and ((role in ('shade_open','vent_open') and not 0<=value<=100)
                or (role in ('wind','glazing_irradiance','fan_power') and value<0)):
            reason='physical_range_invalid'
        values[role]=None if reason else value;reasons[role]=reason
        epochs[role]=sorted({r['epoch'] for r in refs if r.get('epoch') is not None})
    def derived(roles,operation):
        missing=[r for r in roles if values[r] is None]
        return dict(value=None if missing else operation(),missing_inputs=missing)
    interactions={
        'indoor_outdoor_delta_f':derived(['air','outdoor'],lambda:values['air']-values['outdoor']),
        'vent_temperature_proxy_f':derived(['air','outdoor','vent_open'],lambda:(values['air']-values['outdoor'])*values['vent_open']/100),
        'wind_opening_proxy_m_s':derived(['wind','vent_open'],lambda:values['wind']*values['vent_open']/100),
        'solar_aperture_proxy_w_m2':derived(['glazing_irradiance','shade_open'],lambda:values['glazing_irradiance']*values['shade_open']/100)}
    body=dict(schema='earthship-thermal-action-candidate-features/v1',origin=origin,known_at=known_at,
        snapshot_id=snapshot['snapshot_id'],features=base,values=values,unavailable_reasons=reasons,
        interactions=interactions,cohort_id=identity(dict(registry_id=base['registry_id'],source_epochs=epochs)),
        source_epochs=epochs,glazing_scope=glazing_scope,qualification='observed_state_predictive_features_only',
        solar_proxy_is_absorbed_heat=False,mass_proxy_is_building_energy=False,
        action_effect_qualified=False,selected_model_changed=False,automatic_actuation=False)
    return {**body,'candidate_features_id':identity(body)}
