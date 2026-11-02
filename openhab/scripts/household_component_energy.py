"""Shared selected native-component PV into conditional nominal storage."""
from copy import deepcopy
from household.codec import canonical,loads,identity
from household.control_contracts import instant
from weather_learning.production_pv_runtime import ComponentOwner


def project(owner,*,forecast,positions,storage_inputs,load_forecast):
    if not isinstance(owner,ComponentOwner):raise ValueError('explicit selected component model owner required')
    owner.verify()
    from household.forecast_compute import evaluate_selected_component
    products=evaluate_selected_component(owner=owner,forecast=forecast,positions=positions,
        storage_inputs=storage_inputs,load_forecast=load_forecast)
    return _component_result(owner,forecast=forecast,storage_inputs=storage_inputs,products=products)


def _component_result(owner,*,forecast,storage_inputs,products):
    origin=instant(forecast['origin'])
    window=products['component_pv'];raw=window['raw_projection'];pv=window['projection']
    initial=deepcopy(storage_inputs)
    constant=products['constant_storage'];profiled=products['profiled_storage'];unadjusted=products['raw_profiled_storage']
    applied=pv['calibrated_segments']>0
    body=owner.body
    value=dict(status='projected_provisional_calibrated_potential',reason=None,issued_at=origin.isoformat(),
        raw_potential_kwh=raw['potential_pv_kwh'],calibrated_potential_kwh=pv['potential_pv_kwh'],steps=pv['steps'],
        constant_load_storage=constant,profiled_storage=profiled,uncalibrated_profiled_storage=unadjusted,storage_initial_conditions=initial,
        calibration_sha256=body['calibration_sha256'],calibration_model_sha256=body['model']['model_sha256'],
        calibration_policy_sha256=body['policy_sha256'],procedure_sha256=body['procedure_sha256'],baseline_rule=body['baseline_rule'],
        measurement_cohort_sha256=owner.context['measurement_cohort_sha256'],power_policy_sha256=owner.context['power_policy_sha256'],solar_grid_sha256=owner.context['solar_grid_sha256'],
        calibration_scope=pv['calibration_scope'],calibration_mode='experimental_production' if applied else 'raw_component_fallback',
        source_support=pv['source_support'],component_window=window,confidence='experimental_native_component_model',
        physical_calibration_qualified=False,automatic_actuation=False)
    value['output_sha256']=identity(value);owner.verify();return loads(canonical(value))


def project_inputs(owner,context):
    """Compile only the original producer's measured-availability snapshot."""
    from weather_learning.retained_scenarios import RetainedComponentInputs
    from weather_learning.native_forecast import _snapshot,_decode,make_native_component_forecast
    from weather_learning.config import Site
    if type(context) is not RetainedComponentInputs:raise ValueError('verified retained component inputs required')
    prepared=context.to_dict()['prepared']
    for field in ('system','horizon'):
        if prepared[field+'_source']['raw'].encode()!=owner.configurations[field+'_path'][1]:
            raise ValueError('same original household component physical configuration required')
    original=prepared['forecast']
    forcing=make_native_component_forecast(_snapshot(_decode(original['source_original'])),origin=instant(prepared['issued_at']),
        available_by=instant(original['available_by']),horizon_hours=original['horizon_hours'],site=Site(**original['site']))
    result=project(owner,forecast=forcing,positions=prepared['positions'],storage_inputs=prepared['storage_initial_conditions'],load_forecast=prepared['load_forecast'])
    return forcing,result


def project_independent_inputs(owner,*,snapshot,forecast,positions,topology_source,load_source,now,publication_owner=None):
    """Existing selected PV/load/storage kernels without a thermal descendant.

    The coordinator supplies already-frozen, qualified source/geometry inputs.
    No source collection, archive selection, fitting or publication occurs here.
    Geometry and storage failures do not erase an independently valid demand
    forecast; a missing demand model does not erase valid component PV.
    """
    from datetime import timedelta
    from household.evidence import utc
    from household.energy_source_snapshot import IndependentEnergySnapshot
    from household_calibrated_energy import storage_inputs as initial_conditions
    from weather_learning.native_forecast import validate_native_forecast,_snapshot,_decode,make_native_component_forecast
    from weather_learning.config import Site
    from household_ac_load_store import verify_admitted_source
    from household_ac_load_artifact import runtime_manifest as load_runtime
    from household_ac_load_model import project_load
    from household.forecast_graph import evaluate_forecast_products,ForecastOpportunity
    if owner is not None and not isinstance(owner,ComponentOwner):raise ValueError('selected component owner or explicit absence required')
    if publication_owner is not None and not isinstance(publication_owner,ForecastOpportunity):raise ValueError('explicit common forecast opportunity required')
    if not isinstance(snapshot,IndependentEnergySnapshot) or owner is None and publication_owner is None:
        raise ValueError('original independent energy snapshot and guarded publication opportunity required')
    if load_source is not None and not isinstance(load_source,dict):raise ValueError('explicit original load source or unavailable required')
    validate_native_forecast(forecast);origin=instant(forecast['origin']);now=utc(now)
    document=snapshot.to_dict()
    if instant(document['as_of'])!=origin or not origin<=instant(document['created_at'])<=now:
        raise ValueError('same original energy issue and available interpretation required')
    # Load-only opportunities must bind the same owner origin as PV does.
    # Otherwise missing geometry would permit one owner to span issues.
    if publication_owner is not None:publication_owner.bind(origin)
    if owner is not None:
        if owner._origin is not None and owner._origin!=origin:
            raise ValueError('one original component publication opportunity required')
        owner._origin=origin
        if publication_owner is not None and owner.numerical_cache is not publication_owner.numerical_cache:
            if owner.numerical_cache:raise ValueError('one original common numerical cache required')
            owner.numerical_cache=publication_owner.numerical_cache
        if publication_owner is not None:
            bound=getattr(owner,'_publication_opportunity',None)
            if bound is not None and bound is not publication_owner:raise ValueError('one common component publication opportunity required')
            if bound is None:
                specialist_guard=owner.guard
                def common_guard():
                    publication_owner.verify();specialist_guard()
                owner.guard=common_guard;owner._publication_opportunity=publication_owner
    context=publication_owner or owner
    def check():
        if publication_owner is not None:publication_owner.verify()
        if owner is not None:owner.verify()
        current=utc(context.clock())
        if not origin<=now<=current<=origin+timedelta(seconds=85):raise ValueError('independent energy publication opportunity elapsed or future')
    check();initial=initial_conditions(snapshot,topology_source=topology_source,origin=origin)
    completions=getattr(context,'_independent_energy_completions',None)
    if completions is None:completions=context._independent_energy_completions={}
    numerical_completed_at={}
    def completed(name,value):
        key=identity(dict(domain=name,value=value))
        if key not in completions:
            if len(completions)>=1024:raise ValueError('bounded independent completion cache exhausted')
            completions[key]=utc(context.clock()).isoformat()
        numerical_completed_at[name]=completions[key]
    load=None;load_reason='load_model_unavailable'
    if load_source is not None:
        try:
            admitted=verify_admitted_source(load_source,runtime_manifest=load_runtime(),as_of=origin)
        except ValueError:load_reason='retained_load_source_unavailable'
        else:
            node=evaluate_forecast_products(selected_inputs=dict(load_profile=admitted['artifact']['profile'],load_origin=origin.isoformat()),
                initial_state={},scenarios=[dict(scenario_id='baseline',inputs={})],configuration={},
                models={'independent_load':dict(model_id='existing_independent_load_projection/v1',runtime_id=identity(load_runtime()),
                    dependencies=['load_profile','load_origin'],evaluate=lambda d:project_load(d['load_profile'],origin=instant(d['load_origin']),now=now))},
                    cache=context.numerical_cache,guard=check)['baseline']['independent_load']
            if node['status']=='available':
                load=node['value'];load_reason=load['reason']
                if load['status']=='projected':completed('load',load)
            else:load_reason='retained_load_projection_unavailable'
    check();component=None;forcing=None;pv_reason='selected_component_owner_unavailable' if owner is None else 'native_geometry_unavailable'
    if owner is not None and positions is not None:
        if not isinstance(positions,list) or not positions:raise ValueError('explicit nonempty retained geometry or unavailable required')
        try:
            forcing=make_native_component_forecast(_snapshot(_decode(forecast['source_original'])),
                origin=origin,available_by=instant(forecast['available_by']),horizon_hours=24,site=Site(**forecast['site']))
        except ValueError:pv_reason='native_component_forecast_unavailable'
        if forcing is not None:
            check()
            from household.forecast_compute import evaluate_selected_component_nodes
            nodes=evaluate_selected_component_nodes(owner=owner,forecast=forcing,positions=positions,storage_inputs=initial,load_forecast=load)
            if nodes['component_pv']['status']=='available':
                products={name:row['value'] for name,row in nodes.items() if row['status']=='available'}
                for name in ('constant_storage','profiled_storage'):
                    products.setdefault(name,dict(status='unavailable',reason='selected_'+name+'_evaluation_unavailable'))
                products.setdefault('raw_profiled_storage',None)
                component=_component_result(owner,forecast=forcing,storage_inputs=initial,products=products)
                completed('pv',component['component_window'])
                if component['profiled_storage']['status']=='conditional_nominal_simulation':completed('storage',component['profiled_storage'])
                pv_reason=None
            else:pv_reason='selected_pv_evaluation_unavailable'
    check()
    storage=None if component is None else component['profiled_storage']
    statuses=dict(pv=dict(available=component is not None,reason=pv_reason),
        load=dict(available=load is not None and load['status']=='projected',reason=load_reason),
        storage=dict(available=storage is not None and storage['status']=='conditional_nominal_simulation',
            reason=('required_pv_unavailable' if component is None else 'load_model_unavailable' if storage is None else storage['reason'])))
    result=dict(schema='earthship-independent-component-energy/v1',issued_at=origin.isoformat(),assembled_at=utc(context.clock()).isoformat(),
        input_snapshot_id=snapshot.snapshot_id,source_receipt_sha256=document['source_receipt_sha256'],
        original_native_forecast_id=forecast['forecast_sha256'],native_forecast=forcing,
        load_source_id=None if load_source is None else load_source.get('source_sha256'),
        storage_initial_conditions=initial,load_forecast=load,component=component,component_status=statuses,
        numerical_completed_at=numerical_completed_at,
        pv_valid_until=min(origin+timedelta(minutes=15),instant(owner.body['expires_at'])).isoformat()
            if component is not None and component['calibration_mode']=='experimental_production' else (origin+timedelta(minutes=15)).isoformat(),
        model_selection_id=identity(dict(profile=owner.profile,calibration=owner.body) if owner is not None else
            dict(component_owner='unavailable',load_source_id=None if load_source is None else load_source.get('source_sha256'))),
        status='projected' if all(row['available'] for row in statuses.values()) else 'partial',automatic_actuation=False)
    result['receipt_sha256']=identity(result)
    result=loads(canonical(result));check()
    return result
