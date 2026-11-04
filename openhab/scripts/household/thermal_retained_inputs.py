"""Original-input context plus genuinely as-known physical history.

No fact import, synthetic binding, position inference or source acquisition.
"""
from datetime import timedelta
from .codec import canonical,loads,identity
from .state_fields import clock,restore_shared_snapshot
from .features import build_retained_receiver_features
from .thermal_action_features import UNITS,measured_action_roles,action_interactions,attach_candidate_geometry
from .thermal_action_duration import observed_position_duration


def build_retained_action_candidate_inputs(*,snapshot,original_snapshot,history_reader,registry,receiver_roles,
        unbound_reasons,origin,known_at,interpreted_at,glazing_scope,duration_policy,geometry=None,glazing=None):
    if glazing_scope!='glazing_plane':raise ValueError('glazing-plane forcing required, not array PV')
    if not isinstance(registry,list):raise ValueError('explicit measured registry required')
    snapshot=restore_shared_snapshot(snapshot).to_dict()
    original_snapshot=loads(canonical(original_snapshot))
    registry=loads(canonical({'registry':registry}))['registry'];unbound_reasons=loads(canonical(unbound_reasons))
    roles={s['feature_id'] for s in registry}
    if (not isinstance(receiver_roles,list) or len(set(receiver_roles))!=len(receiver_roles)
            or roles&set(receiver_roles) or (roles|set(receiver_roles))&set(unbound_reasons)
            or roles|set(receiver_roles)|set(unbound_reasons)!=set(UNITS)
            or any(not isinstance(v,str) or not 1<=len(v)<=96 for v in unbound_reasons.values())):
        raise ValueError('one explicit measured, receiver-context or unbound owner per role required')
    receiver_roles=list(receiver_roles)
    if glazing is not None:glazing=loads(canonical(glazing))
    if (not isinstance(duration_policy,dict) or set(duration_policy)!={'lookback_seconds','maximum_gap_seconds'}
            or type(duration_policy['lookback_seconds']) is not int or not 1<=duration_policy['lookback_seconds']<=7*86400
            or type(duration_policy['maximum_gap_seconds']) is not int or not 1<=duration_policy['maximum_gap_seconds']<=3600):
        raise ValueError('explicit position-duration policy required')
    duration_policy=loads(canonical(duration_policy));histories={}
    def read(**kwargs):
        key=kwargs['keys'][0]
        if key not in histories:
            spec=next(s for s in registry if s['key']==key);window=spec['window_seconds']
            if spec['feature_id'] in ('shade_open','vent_open'):window=max(window,duration_policy['lookback_seconds'])
            query=dict(kwargs,policy={'limit':4096,'event_from':(clock(origin)-timedelta(seconds=window)).isoformat()})
            rows=history_reader(**query)
            if not isinstance(rows,list) or len(rows)>4096:raise ValueError('bounded original physical history required')
            histories[key]=loads(canonical({'rows':rows}))
        return loads(canonical(histories[key]))['rows']
    receiver=build_retained_receiver_features(snapshot=snapshot,original_snapshot=original_snapshot,
        roles=receiver_roles,origin=origin,known_at=known_at,interpreted_at=interpreted_at)
    physical,measured,reasons,epochs=measured_action_roles(snapshot=snapshot,history_reader=read,
        registry=registry,origin=origin,known_at=known_at)
    values={};provenance={}
    for role in UNITS:
        if role in measured:
            values[role]=measured[role];provenance[role]='as_known_history'
        elif role in receiver_roles:
            feature=receiver['values'][role];values[role]=feature['value'];reasons[role]=feature['reason']
            epochs[role]=receiver['source_epochs'][role];provenance[role]='retained_receiver_context'
        else:
            values[role]=None;reasons[role]=unbound_reasons[role];epochs[role]=[];provenance[role]='explicitly_unbound'
    interactions=action_interactions(values)
    base=dict(schema='earthship-retained-action-features/v1',origin=origin,known_at=known_at,
        snapshot_id=snapshot['snapshot_id'],measured_features=physical,receiver_features=receiver,
        values=values,unavailable_reasons=reasons,source_epochs=epochs,role_provenance=provenance,
        interactions=interactions,glazing_scope=glazing_scope,
        solar_proxy_is_absorbed_heat=False,mass_proxy_is_building_energy=False,
        cohort_id=identity(dict(measured_registry_id=physical['registry_id'],receiver_registry=receiver['registry'],
            source_epochs=epochs,role_provenance=provenance,unbound_reasons=unbound_reasons)),
        physical_measurement_clock_inferred=False,history_fact_created=False,action_effect_qualified=False)
    base={**base,'candidate_features_id':identity(base)}
    durations={}
    for role in ('shade_open','vent_open'):
        spec=next((s for s in registry if s['feature_id']==role),None)
        if spec is None:durations[role]=None;continue
        rows=read(keys=[spec['key']],as_of=origin,known_at=known_at,policy={'limit':4096})
        duration=observed_position_duration(samples=rows,key=spec['key'],origin=origin,known_at=known_at,**duration_policy)
        if duration['observed_duration_seconds'] is not None and (
                values[role]!=duration['position_open_pct'] or epochs[role]!=[duration['source_epoch']]):
            duration=dict(duration,observed_duration_seconds=None,duration_is_lower_bound=False,
                reason='candidate_position_unavailable_or_different')
            duration['duration_id']=identity({k:v for k,v in duration.items() if k!='duration_id'})
        durations[role]=duration
    if (geometry is None)!=(glazing is None):raise ValueError('geometry and glazing must be supplied together')
    angles=None if geometry is None else attach_candidate_geometry(base,geometry=geometry,glazing=glazing)
    combined=dict(values);combined.update({k:v['value'] for k,v in interactions.items()})
    combined.update({role+'_observed_duration_seconds':None if d is None else d['observed_duration_seconds'] for role,d in durations.items()})
    for name in ('solar_elevation_degrees','solar_azimuth_degrees','glazing_incidence_cosine'):
        combined[name]=None if angles is None else angles[name]
    body=dict(schema='earthship-thermal-action-candidate-features/v3',origin=origin,known_at=known_at,
        snapshot_id=snapshot['snapshot_id'],base_features=base,position_durations=durations,geometry_features=angles,
        geometry_unavailable_reason='retained_geometry_not_supplied' if angles is None else None,
        values=combined,cohort_id=identity(dict(base_cohort_id=base['cohort_id'],duration_policy=duration_policy,
            glazing=glazing,geometry_rule=None if angles is None else angles['geometry_feature_rule'])),
        qualification='retained_input_context_and_as_known_measured_history_predictive_only',
        as_served=False,history_fact_created=False,physical_measurement_clock_inferred=False,
        action_effect_qualified=False,selected_model_changed=False,automatic_actuation=False)
    return {**body,'candidate_features_id':identity(body)}
