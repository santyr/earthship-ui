"""Observation-only candidate interactions over the shared feature library.

No fitting, forecast selection or action-effect inference. Explicit source
mapping and glazing-plane forcing prevent array PV from becoming indoor heat.
"""
from .codec import identity
from .features import build_features
from .state_history import _validated

UNITS={'air':'degF','mass_proxy':'degF','outdoor':'degF','wind':'m/s',
       'glazing_irradiance':'W/m2','shade_open':'percent','vent_open':'percent','fan_power':'W'}


def measured_action_roles(*,snapshot,history_reader,registry,origin,known_at):
    """Shared measured-role transform; an unbound role creates no fake source."""
    if not isinstance(registry,list) or len(registry)>len(UNITS):raise ValueError('bounded thermal feature mapping required')
    by_role={s['feature_id']:s for s in registry}
    if len(by_role)!=len(registry) or set(by_role)-set(UNITS):raise ValueError('distinct registered thermal roles required')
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
    return base,values,reasons,epochs


def action_interactions(values):
    """Shared scoped interactions; missing inputs remain unavailable."""
    def derived(roles,operation):
        missing=[r for r in roles if values[r] is None]
        return dict(value=None if missing else operation(),missing_inputs=missing)
    return {
        'indoor_outdoor_delta_f':derived(['air','outdoor'],lambda:values['air']-values['outdoor']),
        'vent_temperature_proxy_f':derived(['air','outdoor','vent_open'],lambda:(values['air']-values['outdoor'])*values['vent_open']/100),
        'wind_opening_proxy_m_s':derived(['wind','vent_open'],lambda:values['wind']*values['vent_open']/100),
        'solar_aperture_proxy_w_m2':derived(['glazing_irradiance','shade_open'],lambda:values['glazing_irradiance']*values['shade_open']/100)}


def build_action_candidate_features(*,snapshot,history_reader,registry,origin,known_at,glazing_scope):
    if glazing_scope!='glazing_plane':raise ValueError('glazing-plane forcing required, not array PV')
    if not isinstance(registry,list) or len(registry)!=len(UNITS):raise ValueError('explicit thermal action feature mapping required')
    if {s['feature_id'] for s in registry}!=set(UNITS):raise ValueError('distinct air/mass and action roles required')
    base,values,reasons,epochs=measured_action_roles(snapshot=snapshot,history_reader=history_reader,
        registry=registry,origin=origin,known_at=known_at)
    interactions=action_interactions(values)
    body=dict(schema='earthship-thermal-action-candidate-features/v1',origin=origin,known_at=known_at,
        snapshot_id=snapshot['snapshot_id'],features=base,values=values,unavailable_reasons=reasons,
        interactions=interactions,cohort_id=identity(dict(registry_id=base['registry_id'],source_epochs=epochs)),
        source_epochs=epochs,glazing_scope=glazing_scope,qualification='observed_state_predictive_features_only',
        solar_proxy_is_absorbed_heat=False,mass_proxy_is_building_energy=False,
        action_effect_qualified=False,selected_model_changed=False,automatic_actuation=False)
    return {**body,'candidate_features_id':identity(body)}


def attach_candidate_geometry(candidate,*,geometry,glazing):
    """Attach exact retained native angles and a geometric incidence feature.

    The cosine is not transmitted irradiance or absorbed heat. Existing model
    geometry, source bytes and selected coefficients are never changed.
    """
    from math import sin,cos,radians,isfinite
    from astro_geometry_series import NativeGeometrySeries
    from .state_fields import clock
    if (candidate.get('schema') not in ('earthship-thermal-action-candidate-features/v1','earthship-retained-action-features/v1')
            or candidate.get('candidate_features_id')!=identity({k:v for k,v in candidate.items() if k!='candidate_features_id'})):
        raise ValueError('original candidate features required')
    if type(geometry) is not NativeGeometrySeries:raise ValueError('validated retained native geometry required')
    if (not isinstance(glazing,dict) or set(glazing)!={'azimuth_degrees','tilt_from_vertical_degrees','has_overhang'}
            or glazing['has_overhang'] is not False):
        raise ValueError('explicit no-overhang glazing geometry required')
    for name,maximum in [('azimuth_degrees',360),('tilt_from_vertical_degrees',90)]:
        value=glazing[name]
        if type(value) not in (float,int) or not isfinite(value) or not 0<=value<=maximum:
            raise ValueError('bounded declared glazing angle required')
    descriptor=geometry.descriptor()
    if clock(descriptor['available_at'])>clock(candidate['known_at']):
        raise ValueError('native geometry was unavailable at candidate origin')
    at=clock(candidate['origin']);elevation=geometry.elevation_degrees(at)
    points=[r for c in geometry.to_dict()['caches'] for r in c['positions'] if clock(r['at'])==at]
    if len(points)!=1:raise ValueError('exact original solar azimuth required')
    azimuth=points[0]['azimuth_degrees'];e=radians(elevation);tilt=radians(glazing['tilt_from_vertical_degrees'])
    incidence=0.0 if elevation<=0 else max(0.0,min(1.0,sin(e)*sin(tilt)+cos(e)*cos(tilt)*cos(radians(azimuth-glazing['azimuth_degrees']))))
    body=dict(schema='earthship-thermal-action-geometry-features/v1',candidate_features=candidate,
        native_geometry=descriptor,glazing=dict(glazing),solar_elevation_degrees=elevation,
        solar_azimuth_degrees=azimuth,glazing_incidence_cosine=incidence,
        geometry_feature_rule='native_exact_origin_no_overhang_plane_cosine/v1',
        transmitted_irradiance_qualified=False,absorbed_heat_qualified=False,
        action_effect_qualified=False,selected_model_changed=False,automatic_actuation=False)
    return {**body,'geometry_features_id':identity(body)}


def build_action_candidate_inputs(*,snapshot,history_reader,registry,origin,known_at,
                                 glazing_scope,duration_policy,geometry=None,glazing=None):
    """Versioned model inputs sharing one original history read per source.

    Extends the frozen v1 candidate without changing its transformation. Geometry
    and duration remain evidence-qualified features, not learned action effects.
    """
    from .codec import canonical,loads
    from .thermal_action_duration import observed_position_duration
    from .state_fields import clock
    from datetime import timedelta
    if (not isinstance(duration_policy,dict)
            or set(duration_policy)!={'lookback_seconds','maximum_gap_seconds'}
            or type(duration_policy['lookback_seconds']) is not int
            or not 1<=duration_policy['lookback_seconds']<=7*86400
            or type(duration_policy['maximum_gap_seconds']) is not int
            or not 1<=duration_policy['maximum_gap_seconds']<=3600):
        raise ValueError('explicit position-duration policy required')
    # Both transformations must see identical originals, even if a live reader
    # would return a newly arrived correction on a second call.
    histories={}
    def read(**kwargs):
        key=kwargs['keys'][0]
        if key not in histories:
            spec=next(s for s in registry if s['key']==key)
            window=spec['window_seconds']
            if spec['feature_id'] in ('shade_open','vent_open'):
                window=max(window,duration_policy['lookback_seconds'])
            query=dict(kwargs,policy={'limit':4096,'event_from':(clock(origin)-timedelta(seconds=window)).isoformat()})
            rows=history_reader(**query)
            if not isinstance(rows,list) or len(rows)>4096:raise ValueError('bounded candidate feature history required')
            histories[key]=loads(canonical({'rows':rows}))
        return loads(canonical(histories[key]))['rows']
    base=build_action_candidate_features(snapshot=snapshot,history_reader=read,registry=registry,
        origin=origin,known_at=known_at,glazing_scope=glazing_scope)
    durations={}
    for role in ('shade_open','vent_open'):
        spec=next(s for s in registry if s['feature_id']==role)
        rows=read(keys=[spec['key']],as_of=origin,known_at=known_at,policy={'limit':4096})
        durations[role]=observed_position_duration(samples=rows,key=spec['key'],origin=origin,
            known_at=known_at,**duration_policy)
        duration=durations[role]
        if duration['observed_duration_seconds'] is not None and (
                base['values'][role]!=duration['position_open_pct']
                or base['source_epochs'][role]!=[duration['source_epoch']]):
            # Different feature windows may legitimately make the base unknown.
            # Do not let the longer duration window silently fill that value.
            duration=dict(duration,observed_duration_seconds=None,duration_is_lower_bound=False,
                          reason='candidate_position_unavailable_or_different')
            duration['duration_id']=identity({k:v for k,v in duration.items() if k!='duration_id'})
            durations[role]=duration
    if (geometry is None)!=(glazing is None):raise ValueError('geometry and glazing must be supplied together')
    angles=None if geometry is None else attach_candidate_geometry(base,geometry=geometry,glazing=glazing)
    values=dict(base['values'])
    values.update({name:value['value'] for name,value in base['interactions'].items()})
    values.update({role+'_observed_duration_seconds':value['observed_duration_seconds'] for role,value in durations.items()})
    for name in ('solar_elevation_degrees','solar_azimuth_degrees','glazing_incidence_cosine'):
        values[name]=None if angles is None else angles[name]
    body=dict(schema='earthship-thermal-action-candidate-features/v2',origin=origin,known_at=known_at,
        snapshot_id=base['snapshot_id'],base_features=base,position_durations=durations,
        geometry_features=angles,geometry_unavailable_reason='retained_geometry_not_supplied' if angles is None else None,
        values=values,cohort_id=identity(dict(base_cohort_id=base['cohort_id'],duration_policy=duration_policy,
            glazing=glazing,geometry_rule=None if angles is None else angles['geometry_feature_rule'])),
        qualification='observed_state_predictive_features_only',action_effect_qualified=False,
        selected_model_changed=False,automatic_actuation=False)
    return {**body,'candidate_features_id':identity(body)}
