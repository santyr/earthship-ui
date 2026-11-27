"""Versioned weather sensitivity from confirmed shared originals.

Normal preparation reads the central result and evaluates two declared cases.
Rendering is a bounded projection, with no replay or source acquisition. Explicit
replay uses original inputs/runtime and independent numerical caches instead.
"""
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import base64,gzip,json
from .contracts import canonical,identity,instant
from .scenarios import _policy,stress_cases

SCHEMA='earthship-original-shared-weather-scenario-report/v1'
PUBLIC_SCHEMA='earthship-production-weather-sensitivity/v2'
MAX_BYTES=16*1024**2
MAX_PUBLIC_BYTES=65536
FIELDS={'schema','inputs','runtime','output','report_sha256'}
INPUT_FIELDS={'shared','shared_inputs_id','thermal_context','weather_inputs','policy','prepared_at'}
ADAPTER_MODULES=('household.state_reader_lease','household.shared_sensitivity_inputs',
    'household.recorded_sensitivity_inputs','weather_learning.component_pv_gain',
    'weather_learning.shared_component_scenarios','weather_learning.native_scenarios',
    'weather_learning.common_native_scenarios','weather_learning.shared_scenario_reporting',
    'weather_learning.scenario_retention','weather_learning.shared_scenario_worker',
    'weather_learning.sensitivity_byte_store','weather_learning.sensitivity_reference_store')


def _adapters():
    import importlib
    result={}
    for name in ADAPTER_MODULES:
        module=importlib.import_module(name);path=Path(module.__file__)
        raw=path.read_bytes()
        if len(raw)>262144:raise ValueError('bounded sensitivity adapter source required')
        result[name]=raw
    return result


def _runtime():
    from .scenario_reporting import _runtime as original_runtime
    sources=_adapters();base=original_runtime()
    value=dict(schema='earthship-shared-sensitivity-runtime/v1',base=base,
        adapter_manifest={name:sha256(raw).hexdigest() for name,raw in sources.items()},
        adapter_source_package={name:base64.b64encode(gzip.compress(raw,mtime=0)).decode() for name,raw in sources.items()})
    value['runtime_id']=identity(value);return value


def _check_runtime(value):
    from .scenario_reporting import _check_runtime as original_check
    if (not isinstance(value,dict) or set(value)!=set('schema base adapter_manifest adapter_source_package runtime_id'.split())
            or value['schema']!='earthship-shared-sensitivity-runtime/v1'
            or value['runtime_id']!=identity({k:v for k,v in value.items() if k!='runtime_id'})):
        raise ValueError('closed original shared sensitivity execution runtime required')
    original_check(value['base']);sources=_adapters()
    expected={name:sha256(raw).hexdigest() for name,raw in sources.items()}
    if value['adapter_manifest']!=expected or value['adapter_source_package']!={
            name:base64.b64encode(gzip.compress(raw,mtime=0)).decode() for name,raw in sources.items()}:
        raise ValueError('original sensitivity adapter execution source required')


def _forcing(data,weather):
    forcing=data['preparation']['energy']['native_forecast']
    if forcing is not None:return forcing
    from .native_forecast import make_native_component_forecast,_snapshot,_decode
    from .config import Site
    native=data['intake']['native_forecast'] if weather is None else weather.to_dict()['native_forecast']
    if 'source_original' not in native:raise ValueError('original forcing source unavailable')
    return make_native_component_forecast(_snapshot(_decode(native['source_original'])),
        origin=instant(native['origin']),available_by=instant(native['available_by']),
        horizon_hours=24,site=Site(**native['site']))


def _contexts_match(data,component,thermal,weather):
    energy=data['preparation']['energy'];original=data['preparation'].get('thermal')
    if (component is None)!=(energy['component'] is None):
        raise ValueError('explicit original selected component availability required')
    if component is not None and component.to_dict()!=data:
        raise ValueError('same original shared component inputs required')
    if (thermal is None)!=(original is None):
        raise ValueError('explicit original common thermal availability required')
    if thermal is not None:
        from .common_native_scenarios import CommonNativeContext
        if type(thermal) is not CommonNativeContext or thermal.to_dict()['preparation']!=original:
            raise ValueError('same original common thermal preparation required')
        if weather is None or thermal.to_dict()['weather_inputs']!=weather.to_dict():
            raise ValueError('same original common thermal weather inputs required')


def _compute(data,policy,component,thermal,weather,guard):
    from .shared_component_scenarios import project_shared_component_scenario
    from .common_native_scenarios import project_common_scenario
    from .native_scenarios import geometry_positions
    forcing=_forcing(data,weather);scenarios=stress_cases(forcing=forcing,policy=policy)
    positions=None if thermal is None else geometry_positions(thermal._native_view())[1]
    rows=[]
    for scenario in scenarios:
        guard()
        energy=None if component is None else project_shared_component_scenario(scenario,component)
        temperatures=None if thermal is None else project_common_scenario(scenario,thermal,positions=positions,guard=guard)
        rows.append(dict(scenario_sha256=scenario['forecast_sha256'],recipe=scenario['recipe'],
            energy=energy,thermal=temperatures))
    return dict(forcing_sha256=forcing['forecast_sha256'],source_initialized_at=forcing['issued_at'],stress=rows,
        joint_status='insufficient_evidence',joint_reason='physical_ghi_and_complete_joint_targets_unavailable',
        uncertainty_scope=policy['uncertainty_scope'],probability_claim=False,physical_calibration_qualified=False,automatic_actuation=False)


@dataclass(frozen=True)
class SharedScenarioReport:
    """Identified original bytes, not confirmation of operational publication."""
    content:bytes
    def __post_init__(self):
        if type(self.content) is not bytes or not 1<=len(self.content)<=MAX_BYTES:
            raise ValueError('bounded original shared scenario report required')
        from household.codec import loads
        value=loads(self.content)
        if (canonical(value)!=self.content or set(value)!=FIELDS or value['schema']!=SCHEMA
                or value['report_sha256']!=identity({k:v for k,v in value.items() if k!='report_sha256'})
                or not isinstance(value['inputs'],dict) or set(value['inputs'])!=INPUT_FIELDS):
            raise ValueError('closed identified shared scenario report required')
    def to_dict(self):return json.loads(self.content)


def prepare_shared_report(shared_inputs,*,component_context,thermal_context,weather_inputs=None,
                          policy,prepared_at,guard=lambda:None):
    from household.shared_sensitivity_inputs import SharedSensitivityInputs
    if type(shared_inputs) is not SharedSensitivityInputs:
        raise ValueError('actual acquired shared originals required for new report preparation')
    data=shared_inputs.to_dict();policy=_policy(policy)
    if not instant(data['reference']['acquired_at'])<=prepared_at<instant(data['reference']['valid_until']):
        raise ValueError('original shared report preparation deadline required')
    _contexts_match(data,component_context,thermal_context,weather_inputs)
    context=None if thermal_context is None else thermal_context.to_dict()
    # Preparation already occurs once in shared originals. Its literal context
    # identity includes it; the closed report location reconstructs it on replay.
    if context is not None:
        context.pop('preparation');context.pop('weather_inputs')
    inputs=dict(shared=data,shared_inputs_id=data['inputs_id'],thermal_context=context,
        weather_inputs=None if weather_inputs is None else weather_inputs.to_dict(),
        policy=policy,prepared_at=prepared_at.isoformat())
    runtime=_runtime();guard()
    output=_compute(data,policy,component_context,thermal_context,weather_inputs,guard)
    value=dict(schema=SCHEMA,inputs=inputs,runtime=runtime,output=output)
    value['report_sha256']=identity(value);_check_runtime(runtime);guard()
    return SharedScenarioReport(canonical(value))


def replay_shared_report(raw,*,guard=lambda:None):
    from household.recorded_sensitivity_inputs import restore_recorded_inputs
    from household.cycle_weather import FrozenWeatherInputs
    from .shared_component_scenarios import prepare_shared_component_context,project_shared_component_scenario
    from .common_native_scenarios import restore_common_context,project_common_scenario
    from .native_scenarios import geometry_positions
    original=SharedScenarioReport(raw);record=original.to_dict();inputs=record['inputs']
    _check_runtime(record['runtime']);guard()
    shared=restore_recorded_inputs(inputs['shared'],expected_inputs_id=inputs['shared_inputs_id']);data=shared.to_dict()
    weather=None if inputs['weather_inputs'] is None else FrozenWeatherInputs(canonical(inputs['weather_inputs']))
    thermal=None
    if inputs['thermal_context'] is not None:
        thermal=restore_common_context(dict(inputs['thermal_context'],preparation=data['preparation']['thermal'],weather_inputs=inputs['weather_inputs']),guard=guard)
    component=None if data['preparation']['energy']['component'] is None else prepare_shared_component_context(
        shared,weather_inputs=weather,replay_only=True,guard=guard)
    _contexts_match(data,component,thermal,weather);policy=_policy(inputs['policy'])
    prepared=instant(inputs['prepared_at'])
    if not instant(data['reference']['acquired_at'])<=prepared<instant(data['reference']['valid_until']):
        raise ValueError('original shared report preparation deadline differs')
    # Only this explicit audit evaluates the retained central numerical products.
    central=stress_cases(forcing=_forcing(data,weather),policy=policy)[0]
    if component is not None:project_shared_component_scenario(central,component,independent_replay=True)
    if thermal is not None:
        project_common_scenario(central,thermal,positions=geometry_positions(thermal._native_view())[1],independent_replay=True,guard=guard)
    load=data['preparation']['energy']['load_forecast'];source=data['intake']['handoff']['sources']['ac_load_source']
    if load is not None:
        from household_ac_load_model import project_load
        if source is None or project_load(source['artifact']['profile'],origin=instant(load['origin']),now=instant(load['assessed_at']))!=load:
            raise ValueError('original learned demand numerical replay differs')
    expected=_compute(data,policy,component,thermal,weather,guard)
    if canonical(expected)!=canonical(record['output']):
        raise ValueError('shared scenario report differs from original numerical inputs')
    _check_runtime(record['runtime']);guard();return original


def production_view(report):
    """No numerical replay, source acquisition or current model selection."""
    if type(report) is not SharedScenarioReport:raise ValueError('original shared scenario report required')
    record=report.to_dict();inputs=record['inputs'];data=inputs['shared'];ref=data['reference'];energy=data['preparation']['energy']
    origin=instant(ref['origin']);until=instant(ref['valid_until']);prepared=instant(inputs['prepared_at'])
    if not origin<=prepared<until:raise ValueError('original shared presentation clocks required')
    cases=[]
    for item in record['output']['stress']:
        electrical=item['energy'];thermal=item['thermal'];pv=None if electrical is None else electrical['pv']['projection']
        raw=None if electrical is None else electrical['pv']['raw_projection']
        storage=None if electrical is None else electrical['profiled_storage']
        available=storage is not None and storage['status']=='conditional_nominal_simulation'
        storage_rows={} if not available else {p['at']:p for p in storage['trajectory']}
        thermal_rows={} if thermal is None else {p['at']:p for p in thermal['trajectory']}
        initial=energy['storage_initial_conditions']['initial_soc_pct']
        trajectory=[]
        for hour in range(1,25):
            at=(origin+timedelta(hours=hour)).isoformat();s=storage_rows.get(at);t=thermal_rows.get(at)
            trajectory.append(dict(at=at,nominal_soc_pct=None if s is None else s['nominal_soc_pct'],
                cumulative_pv_kwh=None if s is None else s['cumulative_potential_pv_kwh'],
                air_f=None if t is None else t['air_f'],north_wall_f=None if t is None else t['mass_f']))
        cases.append(dict(name=item['recipe']['name'],temperature_delta_c=item['recipe']['temperature_delta_c'],
            solar_multiplier=item['recipe']['solar_multiplier'],potential_pv_kwh=None if pv is None else pv['potential_pv_kwh'],
            raw_potential_pv_kwh=None if raw is None else raw['potential_pv_kwh'],
            modeled_captured_pv_kwh=None if not available else storage['modeled_captured_pv_kwh'],
            minimum_nominal_soc_pct=None if not available else min(initial,*(p['nominal_soc_pct'] for p in storage['trajectory'])),
            indoor_air_f=None if thermal is None else thermal['indoor_air_f'],
            north_wall_f=None if thermal is None else thermal['north_wall_f'],
            component_status=energy['component_status'],thermal_status='unavailable' if thermal is None else thermal['status'],
            trajectory=trajectory))
    thermal=data['preparation'].get('thermal');capture=None if thermal is None else thermal['capture']
    initial=energy['storage_initial_conditions']
    load=energy['load_forecast'];component=energy['component']
    def limit(*clocks):return min(instant(c) for c in clocks).isoformat()
    deadlines=dict(pv=None if component is None else limit(ref['valid_until'],energy['pv_valid_until']),
        load=None if load is None or load['status']!='projected' else limit(ref['valid_until'],load['model_valid_until']),
        thermal=None if capture is None else limit(ref['valid_until'],capture['weather_parent']['prefix']['valid_until']))
    deadlines['storage']=None if not energy['component_status']['storage']['available'] else limit(deadlines['pv'],deadlines['load'])
    value=dict(schema=PUBLIC_SCHEMA,generated_at=inputs['prepared_at'],origin=ref['origin'],
        through=(origin+timedelta(hours=24)).isoformat(),valid_until=ref['valid_until'],
        source_forecast_sha256=record['output']['forcing_sha256'],source_initialized_at=record['output']['source_initialized_at'],original_report_sha256=record['report_sha256'],
        policy_sha256=inputs['policy']['policy_sha256'],source_package_sha256=record['runtime']['runtime_id'],
        thermal_model_sha256=None if capture is None else capture['candidate']['artifact_sha256'],
        producer_deployment_sha256=data['intake']['handoff']['producer']['deployment_sha256'],
        shared_state_id=ref['state_id'],shared_bundle_id=ref['bundle_id'],
        input_snapshot_id=ref['input_snapshot_id'],shared_confirmation_id=ref['confirmation_id'],
        initial_soc_pct=initial['initial_soc_pct'],nominal_bank_kwh=initial['nominal_bank_kwh'],
        demand_basis='original_learned_hourly_AC_profile' if deadlines['load'] is not None else 'unavailable',
        component_valid_until=deadlines,charge_context=initial.get('charge_context'),
        cases=cases,joint_status=record['output']['joint_status'],joint_reason=record['output']['joint_reason'],
        probability_claim=False,physical_calibration_qualified=False,automatic_actuation=False)
    value['report_sha256']=identity(value)
    if len(canonical(value))>MAX_PUBLIC_BYTES:raise ValueError('bounded public shared sensitivity view exceeded')
    return value
