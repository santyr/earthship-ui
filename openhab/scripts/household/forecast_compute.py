"""Shared numerical path over frozen original inputs; no acquisition or training.

The raw/current-load baseline is a parity target, not permission to replace the
selected component calibration. Unsupported selection modes are refused.
"""
from .forecast_graph import evaluate_forecast_products
from .codec import identity

def evaluate_cycle_baseline(*,snapshot,system_source,horizon_source,topology_source,metric_source,now,cache,guard):
    from household_pv_model import project_pv
    from .power_flows import project_power_flows
    from household_energy_forecast import _storage,forecast_runtime_manifest
    context=snapshot.to_dict();runtime=identity(forecast_runtime_manifest())
    selected={'weather':snapshot.weather.to_dict(),'system':system_source,'horizon':horizon_source,
      'snapshot':context,'topology':topology_source,'metric':metric_source,'assessment':now.isoformat()}
    # Keep only consumed semantic dependencies in each node's cache key. Physical
    # weather/PV does not depend on unrelated room sensors or the state wrapper ID.
    def pv(d):return project_pv(weather=snapshot.weather,system_source=d['system'],horizon_source=d['horizon'],now=now)
    def flows(d):return project_power_flows(snapshot=snapshot,topology_source=d['topology'],now=now,metric_source=d['metric'])
    def storage(d):return _storage(snapshot,d['array_pv'],d['power_flows'],d['topology'],now)
    models={
      'array_pv':dict(model_id='existing_raw_array_potential/v1',runtime_id=runtime,dependencies=['weather','system','horizon','assessment'],evaluate=pv),
      'power_flows':dict(model_id='existing_power_flows/v1',runtime_id=runtime,dependencies=['snapshot','topology','metric','assessment'],evaluate=flows),
      'nominal_storage':dict(model_id='existing_constant_load_nominal_storage/v1',runtime_id=runtime,dependencies=['snapshot','array_pv','power_flows','topology','assessment'],evaluate=storage)}
    return evaluate_forecast_products(selected_inputs=selected,initial_state={},scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},models=models,cache=cache,guard=guard)['baseline']


def evaluate_selected_component(*, owner, forecast, positions, storage_inputs, load_forecast):
    """Actual selected PV/storage kernels, sharing one owner-local bounded DAG.

    The cache belongs to one verified ComponentOwner/publication opportunity.
    Independent replay constructs a new owner and therefore an independent cache.
    No acquisition, selector, training or publication occurs here.
    """
    from datetime import timedelta
    from .control_contracts import instant
    from household_pv_model import simulate_storage
    from household_profiled_storage import simulate_profiled_storage
    origin = instant(forecast['origin'])
    initial = storage_inputs
    runtime = owner.profile['runtime_sha256']
    selected = dict(native_forecast=forecast, solar_positions=positions,
        pv_selection=identity({'profile':owner.profile,'calibration':owner.body}),
        constant_initial={k:initial[k] for k in ('reason','current_load_reason',
                          'initial_soc_pct','nominal_bank_kwh','current_load_w')},
        profiled_initial={k:initial[k] for k in ('reason','initial_soc_pct','nominal_bank_kwh')},
        load_forecast=load_forecast)
    def pv(dependencies):
        return owner.project(forecast=dependencies['native_forecast'],
            positions=dependencies['solar_positions'],start=origin,end=origin+timedelta(hours=24))
    def constant(dependencies):
        initial = dependencies['constant_initial']
        reason = initial['reason'] or initial['current_load_reason']
        if reason is not None:
            return dict(status='unavailable',reason=reason)
        return dict(simulate_storage(steps=dependencies['calibrated_steps'],
            initial_soc_pct=initial['initial_soc_pct'],nominal_bank_kwh=initial['nominal_bank_kwh'],
            load_ac_w=initial['current_load_w']),status='conditional_nominal_simulation',reason=None)
    def profiled(dependencies, steps_key, raw=False):
        initial, load = dependencies['profiled_initial'], dependencies['load_forecast']
        available = isinstance(load,dict) and load.get('status')=='projected'
        load_reason = 'load_model_unavailable' if load is None else load.get('reason') or 'load_model_unavailable'
        reason = initial['reason'] or (None if available else load_reason)
        if reason is not None:
            return None if raw else dict(status='unavailable',reason=reason)
        if instant(load['origin']) != origin:
            raise ValueError('same original component and learned-load origin required')
        return dict(simulate_profiled_storage(steps=dependencies[steps_key],
            initial_soc_pct=initial['initial_soc_pct'],nominal_bank_kwh=initial['nominal_bank_kwh'],
            load_forecast=load),status='conditional_nominal_simulation',reason=None)
    def node(name, dependencies, evaluate):
        return dict(model_id=name+'/v1',runtime_id=runtime,dependencies=dependencies,evaluate=evaluate)
    models = dict(
        component_pv=node('selected_native_component_pv',
            ['native_forecast','solar_positions','pv_selection'],pv),
        calibrated_steps=node('selected_calibrated_steps',['component_pv'],
            lambda d:d['component_pv']['projection']['steps']),
        raw_steps=node('selected_raw_steps',['component_pv'],
            lambda d:d['component_pv']['raw_projection']['steps']),
        constant_storage=node('existing_constant_load_storage',
            ['calibrated_steps','constant_initial'],constant),
        profiled_storage=node('existing_profiled_load_storage',
            ['calibrated_steps','profiled_initial','load_forecast'],
            lambda d:profiled(d,'calibrated_steps')),
        raw_profiled_storage=node('existing_raw_profiled_load_storage',
            ['raw_steps','profiled_initial','load_forecast'],
            lambda d:profiled(d,'raw_steps',True)))
    owner.verify()
    result = evaluate_forecast_products(selected_inputs=selected,initial_state={},
        scenarios=[dict(scenario_id='baseline',inputs={})],configuration={},models=models,
        cache=owner.numerical_cache,guard=owner.verify)['baseline']
    # Preserve the existing receipt contract: a kernel refusal aborts this
    # emission, rather than making a partial result look fully projected.
    if any(row['status']!='available' for row in result.values()):
        raise ValueError('selected component numerical graph unavailable')
    owner.verify()
    return {name:row['value'] for name,row in result.items()}
