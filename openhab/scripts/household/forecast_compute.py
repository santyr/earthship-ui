"""Shared numerical path over frozen original inputs; no acquisition or training.

The raw/current-load baseline is a parity target, not permission to replace the
selected component calibration. Unsupported selection modes are refused.
"""
from .forecast_graph import evaluate_forecast_products
from .codec import identity,canonical

def evaluate_cycle_baseline(*,snapshot,system_source,horizon_source,topology_source,metric_source,now,cache,guard):
    from household_pv_model import project_pv
    from .power_flows import project_power_flows
    from household_energy_forecast import _storage,forecast_runtime_manifest
    from .weather_context import project_weather
    from .state_fields import clock
    context=snapshot.to_dict();runtime=identity(forecast_runtime_manifest())
    weather=project_weather(snapshot.weather)
    if now<clock(snapshot.weather.prepared.to_dict()['snapshot']['created_at']):
        raise ValueError('PV model precedes original context availability')
    if now<clock(context['created_at']):
        raise ValueError('flow projection precedes original snapshot availability')
    energy=context['domains']['energy'];policy=context['temporal_policy']
    flow_roles=('battery_power_w','pv_output_power_w','inverter_output_w','estimated_load_w')
    selected=dict(weather={key:weather.get(key) for key in
        ('origin','horizon_hours','hourly_forecast','solar_geometry')},
        system=system_source,horizon=horizon_source,topology=topology_source,
        metric=metric_source,assessment=now.isoformat(),
        flow_inputs=dict(as_of=context['as_of'],
            fields={role:energy[role] for role in flow_roles},
            max_age_seconds={role:policy['max_age_seconds'].get(role) for role in flow_roles}),
        storage_inputs=dict(as_of=context['as_of'],
            fields={role:energy[role] for role in ('battery_soc','estimated_load_w','charger_phase') if role in energy},
            battery_soc_max_age=policy['max_age_seconds'].get('battery_soc'),
            max_skew_seconds=policy['max_skew_seconds'],
            configuration=snapshot.energy_configuration.to_dict(),
            configuration_sha256=context['energy_configuration_sha256']))
    pv_metadata={key:weather[key] for key in
                 ('weather_context_sha256','original_capture_sha256','weather_rows_sha256')}
    def pv(d):
        out=project_pv(weather=snapshot.weather,system_source=d['system'],horizon_source=d['horizon'],now=now)
        return {key:value for key,value in out.items() if key not in {*pv_metadata,'projection_sha256'}}
    def flows(d):
        out=project_power_flows(snapshot=snapshot,topology_source=d['topology'],now=now,metric_source=d['metric'])
        return {key:value for key,value in out.items() if key not in
                ('snapshot_id','energy_configuration_sha256','projection_sha256')}
    def storage(d):return _storage(snapshot,d['array_pv'],d['storage_load'],d['topology'],now)
    models={
      'array_pv':dict(model_id='existing_raw_array_potential/v2',runtime_id=runtime,dependencies=['weather','system','horizon','assessment'],evaluate=pv),
      'power_flows':dict(model_id='existing_power_flows/v2',runtime_id=runtime,dependencies=['flow_inputs','topology','metric','assessment'],evaluate=flows),
      'storage_load':dict(model_id='existing_storage_load_slice/v1',runtime_id=runtime,dependencies=['power_flows'],evaluate=lambda d:{'household_load_w':d['power_flows']['household_load_w']}),
      'nominal_storage':dict(model_id='existing_constant_load_nominal_storage/v2',runtime_id=runtime,dependencies=['storage_inputs','array_pv','storage_load','topology','assessment'],evaluate=storage)}
    result=evaluate_forecast_products(selected_inputs=selected,initial_state={},scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},models=models,cache=cache,guard=guard)['baseline']
    # Rebind lineage outside the numerical cache. A new snapshot ID or weather
    # envelope does not rerun identical physics, and never acquires old lineage.
    for name,metadata in (('array_pv',pv_metadata),('power_flows',
            dict(snapshot_id=snapshot.snapshot_id,energy_configuration_sha256=context['energy_configuration_sha256']))):
        if result[name]['status']=='available':
            value={**result[name]['value'],**metadata}
            value['projection_sha256']=identity(value);result[name]['value']=value
    return result


def evaluate_selected_component(*, owner, forecast, positions, storage_inputs, load_forecast):
    """Preserve the existing complete component receipt contract."""
    result=evaluate_selected_component_nodes(owner=owner,forecast=forecast,positions=positions,
        storage_inputs=storage_inputs,load_forecast=load_forecast)
    if any(row['status']!='available' for row in result.values()):
        raise ValueError('selected component numerical graph unavailable')
    return {name:row['value'] for name,row in result.items()}


def evaluate_selected_component_nodes(*, owner, forecast, positions, storage_inputs, load_forecast):
    """Actual selected PV/storage kernels, sharing one owner-local bounded DAG.

    The cache belongs to one verified ComponentOwner/publication opportunity.
    Independent replay constructs a new owner and therefore an independent cache.
    No acquisition, selector, training or publication occurs here.
    """
    from datetime import timedelta
    from .control_contracts import instant
    from household_pv_model import simulate_storage
    from household_profiled_storage import simulate_profiled_storage,storage_steps,storage_turns
    origin = instant(forecast['origin'])
    initial = storage_inputs
    runtime = owner.profile['runtime_sha256']
    selected = dict(native_forecast=forecast, solar_positions=positions,
        pv_selection=identity({'profile':owner.profile,'calibration':owner.body}),
        constant_initial={k:initial[k] for k in ('reason','current_load_reason',
                          'initial_soc_pct','nominal_bank_kwh','current_load_w')},
        profiled_initial={k:initial[k] for k in ('reason','initial_soc_pct','nominal_bank_kwh')},
        load_forecast=load_forecast)
    if 'charge_context' in initial:
        selected['constant_initial']['charge_context']=initial['charge_context']
        selected['profiled_initial']['charge_context']=initial['charge_context']
    def charging(value,initial):
        return dict(value,charge_context=initial['charge_context']) if 'charge_context' in initial else value
    def pv(dependencies):
        return owner.project(forecast=dependencies['native_forecast'],
            positions=dependencies['solar_positions'],start=origin,end=origin+timedelta(hours=24))
    def constant(dependencies):
        initial = dependencies['constant_initial']
        reason = initial['reason'] or initial['current_load_reason']
        if reason is not None:
            return dict(status='unavailable',reason=reason)
        return charging(dict(simulate_storage(steps=dependencies['calibrated_steps'],
            initial_soc_pct=initial['initial_soc_pct'],nominal_bank_kwh=initial['nominal_bank_kwh'],
            load_ac_w=initial['current_load_w']),status='conditional_nominal_simulation',reason=None),initial)
    def profiled(dependencies, steps_key, raw=False):
        initial, load = dependencies['profiled_initial'], dependencies['load_forecast']
        available = isinstance(load,dict) and load.get('status')=='projected'
        load_reason = 'load_model_unavailable' if load is None else load.get('reason') or 'load_model_unavailable'
        reason = initial['reason'] or (None if available else load_reason)
        if reason is not None:
            return None if raw else dict(status='unavailable',reason=reason)
        if instant(load['origin']) != origin:
            raise ValueError('same original component and learned-load origin required')
        result=simulate_profiled_storage(steps=dependencies[steps_key],
            initial_soc_pct=initial['initial_soc_pct'],nominal_bank_kwh=initial['nominal_bank_kwh'],
            load_forecast=load,include_native_points=not raw)
        if not raw:
            result['native_turns']=storage_turns(result.pop('native_points'))
        return charging(dict(result,status='conditional_nominal_simulation',reason=None),initial)
    def node(name, dependencies, evaluate):
        return dict(model_id=name+'/v1',runtime_id=runtime,dependencies=dependencies,evaluate=evaluate)
    def aligned(rows):
        if (not isinstance(rows,list) or not 1<=len(rows)<=576 or
                any(not isinstance(r,dict) or set(r)!={'start','end','potential_pv_kwh'} for r in rows)):
            raise ValueError('closed bounded original PV steps required')
        return storage_steps([dict(start=r['start'],end=r['end'],value=r['potential_pv_kwh']) for r in rows],origin=origin,hours=24)
    models = dict(
        component_pv=node('selected_native_component_pv',
            ['native_forecast','solar_positions','pv_selection'],pv),
        calibrated_steps=node('selected_calibrated_steps',['component_pv'],
            lambda d:aligned(d['component_pv']['projection']['steps'])),
        raw_steps=node('selected_raw_steps',['component_pv'],
            lambda d:aligned(d['component_pv']['raw_projection']['steps'])),
        constant_storage=node('existing_constant_load_storage',
            ['calibrated_steps','constant_initial'],constant),
        profiled_storage=node('profiled_load_storage_with_extrema',
            ['calibrated_steps','profiled_initial','load_forecast'],
            lambda d:profiled(d,'calibrated_steps')),
        raw_profiled_storage=node('existing_raw_profiled_load_storage',
            ['raw_steps','profiled_initial','load_forecast'],
            lambda d:profiled(d,'raw_steps',True)))
    owner.verify()
    result = evaluate_forecast_products(selected_inputs=selected,initial_state={},
        scenarios=[dict(scenario_id='baseline',inputs={})],configuration={},models=models,
        cache=owner.numerical_cache,guard=owner.verify)['baseline']
    owner.verify()
    return result


def evaluate_profiled_cycle(*, profile, pv_steps, original_storage, origin, now,
                            runtime_id, cache, guard):
    """The native cycle's existing learned-load and raw-PV storage kernels."""
    from household_ac_load_model import project_load
    from household_profiled_storage import simulate_profiled_storage
    selected = dict(load_profile=profile, pv_steps=pv_steps,
        storage_initial={key:original_storage.get(key) for key in
                         ('status','initial_soc_pct','nominal_bank_kwh')},
        origin=origin.isoformat(),assessment=now.isoformat())
    if 'charge_context' in original_storage:selected['storage_initial']['charge_context']=original_storage['charge_context']
    def load(dependencies):
        return None if dependencies['load_profile'] is None else project_load(
            dependencies['load_profile'],origin=origin,now=now)
    def storage(dependencies):
        load = dependencies['load_forecast']
        reason = 'load_model_unavailable' if load is None else load['reason']
        initial = dependencies['storage_initial']
        value = None
        if reason is None:
            if initial['status'] != 'conditional_nominal_simulation':
                reason = 'original_storage_inputs_unavailable'
            else:
                value = simulate_profiled_storage(steps=dependencies['pv_steps'],
                    initial_soc_pct=initial['initial_soc_pct'],nominal_bank_kwh=initial['nominal_bank_kwh'],
                    load_forecast=load)
                if 'charge_context' in initial:value['charge_context']=initial['charge_context']
        return dict(storage=value,reason=reason)
    models = dict(
        load_forecast=dict(model_id='existing_hourly_ac_profile/v1',runtime_id=runtime_id,
            dependencies=['load_profile','origin','assessment'],evaluate=load),
        profiled_storage=dict(model_id='existing_native_profiled_storage/v1',runtime_id=runtime_id,
            dependencies=['load_forecast','pv_steps','storage_initial'],evaluate=storage))
    result = evaluate_forecast_products(selected_inputs=selected,initial_state={},
        scenarios=[dict(scenario_id='baseline',inputs={})],configuration={},models=models,
        cache=cache,guard=guard)['baseline']
    if any(row['status']!='available' for row in result.values()):
        raise ValueError('native profiled numerical graph unavailable')
    return {name:row['value'] for name,row in result.items()}


def evaluate_thermal_weather(*, prepared, weather_context, runtime_id, cache, guard, include_rollout_trace=False):
    """Existing frozen thermal rollout and its weather view, without acquisition.

    Sensor/model binding and decision-time applicability remain caller gates.
    Snapshot/capture identities are rebound after numerical cache lookup.
    Weather is an independent node, never an output inferred from temperatures.
    """
    from .thermal_model import PreparedProjection, project
    from .weather_context import PreparedWeatherContext, project_weather
    if prepared is not None and not isinstance(prepared,PreparedProjection):
        raise ValueError('frozen original thermal context required')
    if weather_context is not None and not isinstance(weather_context,PreparedWeatherContext):
        raise ValueError('frozen original weather context required')
    if (prepared is not None and weather_context is not None
            and canonical(prepared.to_dict()) != canonical(weather_context.prepared.to_dict())):
        raise ValueError('original weather model binding differs')
    selected, models = {}, {}
    thermal_metadata = None
    if prepared is not None:
        value = prepared.to_dict()
        thermal_metadata = dict(snapshot=value['snapshot'],prepared_sha256=value['prepared_sha256'],
            original_capture_sha256=value['original_capture_sha256'],
            executing_runtime_sha256=identity(value['executing_runtime']))
        selected['thermal_inputs'] = {key:item for key,item in value.items() if key not in
            ('snapshot','prepared_sha256','original_capture_sha256','executing_runtime')}
        def thermal(dependencies):
            projected=project(prepared,include_rollout_trace=True) if include_rollout_trace else project(prepared)
            out=projected['projection'] if include_rollout_trace else projected
            numerical={key:item for key,item in out.items() if key not in {*thermal_metadata,'projection_sha256'}}
            if include_rollout_trace:
                return dict(projection=numerical,trace={k:v for k,v in projected['trace'].items() if k not in ('trace_id','prepared_sha256','projection_sha256')})
            return numerical
        models['thermal'] = dict(model_id='existing_frozen_thermal_rollout_with_trace/v2' if include_rollout_trace else 'existing_frozen_thermal_rollout/v1',
            runtime_id=runtime_id,dependencies=['thermal_inputs'],evaluate=thermal)
    if weather_context is not None:
        selected['weather_context'] = weather_context.to_dict()
        models['weather'] = dict(model_id='existing_frozen_weather_view/v1',
            runtime_id=runtime_id,dependencies=['weather_context'],
            evaluate=lambda dependencies:project_weather(weather_context))
    if not models:
        return {}
    result = evaluate_forecast_products(selected_inputs=selected,initial_state={},
        scenarios=[dict(scenario_id='baseline',inputs={})],configuration={},models=models,
        cache=cache,guard=guard)['baseline']
    if thermal_metadata is not None and result['thermal']['status']=='available':
        cached=result['thermal']['value']
        value = {**(cached['projection'] if include_rollout_trace else cached),**thermal_metadata}
        value['projection_sha256'] = identity(value)
        result['thermal']['value'] = value
        if include_rollout_trace:
            trace={**cached['trace'],'prepared_sha256':thermal_metadata['prepared_sha256'],'projection_sha256':value['projection_sha256']}
            trace['trace_id']=identity(trace)
            result['thermal_trace']={'status':'available','value':trace}
    return result
