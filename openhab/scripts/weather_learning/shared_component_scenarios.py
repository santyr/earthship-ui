"""Shared-original PV and learned-load storage for bounded sensitivity cases.

The original native owner verifies its exact original source/model/configuration.
This adapter grants no native admission to constructed data. Only the shared
gain kernel and existing storage DAG evaluate hypothetical cases. No clock,
measurement, demand fit, charge phase or publication authority is invented.
"""
from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import json
from .contracts import canonical,identity,instant
from .component_pv_gain import apply_component_gain
from .scenarios import validate_scenario,ScenarioForcing

SCHEMA = 'earthship-shared-component-sensitivity/v1'
MAX_SCENARIOS = 8
MAX_CACHE_ENTRIES = 64
MAX_PROJECTION_BYTES = 4 * 1024**2
_SEAL = object()


def _sources():
    from . import component_pv_gain
    return {str(path):sha256(path.read_bytes()).hexdigest() for path in
            (Path(__file__),Path(component_pv_gain.__file__))}


class SharedComponentContext:
    __slots__ = ('_shared','_owner','_positions','_pins','_cache','_seen','_refusal','_seal')

    def __init__(self,*args,**kwargs):
        raise TypeError('prepare an original shared component context')

    def __setattr__(self,name,value):
        raise AttributeError('shared component inputs are immutable')

    def to_dict(self):
        if getattr(self,'_seal',None) is not _SEAL:
            raise ValueError('verified original shared component context required')
        return self._shared.to_dict()

    def verify(self):
        if getattr(self,'_seal',None) is not _SEAL:
            raise ValueError('verified original shared component context required')
        if self._refusal is not None:raise self._refusal
        try:
            if _sources()!=self._pins:
                raise ValueError('sensitivity execution source changed')
            if len(self._seen)>MAX_SCENARIOS or len(self._cache)>MAX_CACHE_ENTRIES:
                raise ValueError('bounded original sensitivity opportunity exhausted')
            return self._owner.verify()
        except Exception as error:
            object.__setattr__(self,'_refusal',error)
            raise


def prepare_shared_component_context(shared_inputs, *, weather_inputs=None,replay_only=False,guard=lambda:None):
    from household.shared_sensitivity_inputs import SharedSensitivityInputs
    from household.recorded_sensitivity_inputs import RecordedSensitivityInputs
    from household.source_handoff import FrozenForecastIntake
    from .production_pv_runtime import ComponentOwner
    if (type(replay_only) is not bool or
            type(shared_inputs) is not SharedSensitivityInputs and not (replay_only and type(shared_inputs) is RecordedSensitivityInputs)):
        raise ValueError('validated original shared sensitivity inputs required')
    data=shared_inputs.to_dict();energy=data['preparation']['energy']
    if energy['component'] is None or data['intake']['component_selection'] is None:
        raise ValueError('original selected component forecast unavailable')
    guard();frozen=FrozenForecastIntake(canonical(data['intake']))
    positions=frozen.positions(weather_inputs)
    if not isinstance(positions,list) or not 1<=len(positions)<=900:
        raise ValueError('complete original component geometry required')
    origin=instant(energy['issued_at'])
    # for_replay validates the literal original fit/profile/configuration and
    # source package at its original issue. It grants no current fit or serving
    # status. Actual report freshness remains the original shared deadline.
    owner=ComponentOwner.for_replay(frozen,clock=lambda:origin,guard=guard)
    component=energy['component'];window=component['component_window']
    if (window['calibration_sha256']!=owner.body['calibration_sha256'] or
            component['calibration_model_sha256']!=owner.body['model']['model_sha256'] or
            component['storage_initial_conditions']!=energy['storage_initial_conditions'] or
            window['mode'] not in ('selected_native_gain','native_components_raw_fallback')):
        raise ValueError('same original component model and storage context required')
    result=object.__new__(SharedComponentContext)
    for key,value in dict(_shared=shared_inputs,_owner=owner,_positions=canonical(positions),
                          _pins=_sources(),_cache={},_seen=set(),_refusal=None,_seal=_SEAL).items():
        object.__setattr__(result,key,value)
    result.verify();return result


class _ScenarioOwner:
    """Private supplied DAG adapter, never a ComponentOwner or an admission."""
    def __init__(self,context,*,independent_cache=None):
        self.context=context;self.body=context._owner.body
        self.profile=dict(runtime_sha256=identity(dict(original=context._owner.profile['runtime_sha256'],
            sensitivity=context._pins)),original_profile_sha256=identity(context._owner.profile))
        self.numerical_cache=context._cache if independent_cache is None else independent_cache

    def verify(self):return self.context.verify()

    def project(self,*,forecast,positions,start,end):
        from household_pv_components import project_window_components
        scenario=ScenarioForcing(canonical(forecast));v=validate_scenario(scenario)
        self.verify();original=self.context.to_dict()['preparation']['energy']['component']['component_window']
        owner=self.context._owner
        system=json.loads(owner.configurations['system_path'][1])
        horizon=json.loads(owner.configurations['horizon_path'][1])
        raw=project_window_components(array=system['array'],forecast=scenario,positions=positions,
            start=start,end=end,timezone_name=v['site']['timezone'],horizon_profile=horizon['profile'])
        if original['mode']=='selected_native_gain':
            projection=apply_component_gain(raw,self.body,start=start)
            projection['schema']='earthship-calibrated-constructed-component-pv/v1'
            projection['projection_sha256']=identity({k:v for k,v in projection.items() if k!='projection_sha256'})
        else:
            projection=deepcopy(raw);projection.pop('projection_sha256')
            projection.update(schema='earthship-raw-constructed-component-pv/v1',calibration_scope='none',calibrated_segments=0,
                raw_fallback_segments=len(raw['segments']))
            projection['projection_sha256']=identity(projection)
        result=dict(schema='earthship-constructed-component-window/v1',
            mode=original['mode'],reason=original['reason'],calibration_sha256=self.body['calibration_sha256'],
            raw_projection=raw,projection=projection,issued=False,
            physical_calibration_qualified=False,automatic_actuation=False)
        result['window_sha256']=identity(result);self.verify();return result


def project_shared_component_scenario(scenario, context, *, independent_replay=False):
    if type(context) is not SharedComponentContext or type(independent_replay) is not bool:
        raise ValueError('verified shared component context and explicit replay mode required')
    context.verify();v=validate_scenario(scenario);data=context.to_dict()
    energy=data['preparation']['energy'];component=energy['component']
    if v['horizon_hours']!=24 or v['original_forecast']!=energy['native_forecast']:
        raise ValueError('same complete original shared component forcing required')
    central=v['recipe']['name']=='central'
    if independent_replay and not central:
        raise ValueError('independent baseline replay requires the central scenario')
    pin=v['forecast_sha256']
    if pin not in context._seen:
        if len(context._seen)>=MAX_SCENARIOS:
            raise ValueError('bounded original sensitivity scenario count exhausted')
        context._seen.add(pin)
    reused=central and not independent_replay
    if reused:
        window=component['component_window']
        products=dict(constant_storage=component['constant_load_storage'],
            profiled_storage=component['profiled_storage'],
            raw_profiled_storage=component['uncalibrated_profiled_storage'])
    else:
        from household.forecast_compute import evaluate_selected_component_nodes
        nodes=evaluate_selected_component_nodes(owner=_ScenarioOwner(context,
            independent_cache={} if independent_replay else None),forecast=v,
            positions=json.loads(context._positions),storage_inputs=energy['storage_initial_conditions'],
            load_forecast=energy['load_forecast'])
        if any(row['status']!='available' for row in nodes.values()):
            raise ValueError('original shared component sensitivity graph unavailable')
        values={name:row['value'] for name,row in nodes.items()}
        window=values['component_pv'];products={key:values[key] for key in
            ('constant_storage','profiled_storage','raw_profiled_storage')}
    parity=None
    if independent_replay:
        baseline=component['component_window']
        if (window['projection']['steps']!=baseline['projection']['steps'] or
                window['raw_projection']['steps']!=baseline['raw_projection']['steps'] or
                products['constant_storage']!=component['constant_load_storage'] or
                products['profiled_storage']!=component['profiled_storage'] or
                products['raw_profiled_storage']!=component['uncalibrated_profiled_storage']):
            raise ValueError('central shared component scenario differs from original numerical products')
        parity=0.0
    result=dict(schema=SCHEMA,scenario_sha256=pin,original_reference=data['reference'],
        pv=window,**products,storage_initial_conditions=energy['storage_initial_conditions'],
        load_forecast=energy['load_forecast'],baseline_reused=reused,
        independent_replay_performed=independent_replay,central_parity_max_abs=parity,
        original_valid_until=data['reference']['valid_until'],
        physical_calibration_qualified=False,probability_claim=False,automatic_actuation=False)
    context.verify();result['projection_sha256']=identity(result)
    if len(canonical(result))>MAX_PROJECTION_BYTES:
        raise ValueError('bounded shared component sensitivity projection required')
    return deepcopy(result)
