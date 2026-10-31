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
