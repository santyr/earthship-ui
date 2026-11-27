"""Bounded optional sensitivity worker over confirmed shared originals.

Execute in the original producer's numerical namespace, with explicit retained
adapter overlays. This module does not select a model, query observations, fit,
or create legacy energy/plan receipts. Installation remains a separate action.
"""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import time
from .contracts import canonical, identity, instant
from .shadow import ShadowStore, _directory
from .worker import collector_lock
from .scenario_retention import _read, _write, _zip, _unzip, archive_compact, restore_compact, retain_compact

MAX_INPUT_BYTES = 16 * 1024**2
PREPARATION_SCHEMA = 'earthship-shared-sensitivity-worker-preparation/v1'
PREPARATION_SCHEMA_V2 = 'earthship-shared-sensitivity-worker-preparation/v2'
PREPARATION_SCHEMA_V3 = 'earthship-shared-sensitivity-worker-preparation/v3'
ISSUE_SCHEMA = 'earthship-shared-sensitivity-worker-issue/v1'
ACQUISITION_SCHEMA = 'earthship-shared-sensitivity-acquisition/v1'


def _acquisition_binding(reference, policy, runtime):
    return dict(schema='earthship-shared-sensitivity-acquisition-opportunity/v1',
        **{k:reference[k] for k in ('store','bundle_id','preparation_id','inputs_id','origin','valid_until')},
        policy_sha256=policy['policy_sha256'],runtime_id=runtime['runtime_id'])


def _validate_acquisition(value, *, binding=None):
    from household.recorded_sensitivity_inputs import REF_FIELDS
    from household.state_fields import DIGEST
    fields={'schema','binding','reference','prepared_at','acquisition_sha256'}
    if (not isinstance(value,dict) or set(value)!=fields or value['schema']!=ACQUISITION_SCHEMA
            or len(canonical(value))>16384
            or value['acquisition_sha256']!=identity({k:v for k,v in value.items() if k!='acquisition_sha256'})):
        raise ValueError('closed original sensitivity acquisition required')
    ref=value['reference'];bound=value['binding']
    if (not isinstance(ref,dict) or set(ref)!=REF_FIELDS
            or ref['schema']!='earthship-shared-sensitivity-input-reference/v1'
            or ref['reference_id']!=identity({k:v for k,v in ref.items() if k!='reference_id'})
            or ref['automatic_actuation'] is not False or not isinstance(bound,dict)
            or set(bound)!=set('schema store bundle_id preparation_id inputs_id origin valid_until policy_sha256 runtime_id'.split())
            or bound['schema']!='earthship-shared-sensitivity-acquisition-opportunity/v1'
            or any(bound[k]!=ref[k] for k in ('store','bundle_id','preparation_id','inputs_id','origin','valid_until'))
            or binding is not None and bound!=binding
            or not instant(ref['origin'])<=instant(ref['acquired_at'])<=instant(value['prepared_at'])<instant(ref['valid_until'])):
        raise ValueError('original sensitivity acquisition binding or clock differs')
    for key in ('bundle_id','preparation_id','inputs_id','policy_sha256','runtime_id'):
        if not isinstance(bound[key],str) or not DIGEST.fullmatch(bound[key]):
            raise ValueError('original sensitivity acquisition digest required')
    return value


def _original_namespace(inputs, *, guard):
    from household_cycle_deploy import verify_stage
    from . import scenario_reporting
    source = inputs.to_dict()['intake']['handoff']['producer']
    stage = Path(source['stage'])
    record = verify_stage(stage, expected_deployment_sha256=source['deployment_sha256'])
    if scenario_reporting.ROOT.resolve() != (stage/'sources').resolve():
        raise ValueError('execute sensitivity in the exact original numerical namespace')
    guard()
    return record


def _binding(inputs, policy, runtime):
    data = inputs.to_dict(); ref = data['reference']
    return dict(schema='earthship-shared-sensitivity-opportunity/v1',
        store=ref['store'], bundle_id=ref['bundle_id'], preparation_id=ref['preparation_id'],
        inputs_id=ref['inputs_id'], origin=ref['origin'], valid_until=ref['valid_until'],
        producer=data['intake']['handoff']['producer'],
        policy_sha256=policy['policy_sha256'], runtime_id=runtime['runtime_id'])


def _capture(inputs, store, *, prepared_at, guard, owner=None):
    from household.weather_originals import read_weather_inputs, read_thermal_inputs
    from .common_native_scenarios import prepare_common_context
    data = inputs.to_dict(); intake = data['intake']; prepared = data['preparation']
    from household.shared_sensitivity_inputs import original_read_scope
    from household.weather_originals import retained_input_reads
    with original_read_scope(store,guard=guard,owner=owner), retained_input_reads():
        weather = None if intake['weather_retention'] is None else read_weather_inputs(store, intake['weather_retention'])
        frozen_thermal = None if prepared.get('thermal') is None else read_thermal_inputs(store, intake['thermal_retention'],guard=guard)
    # Frozen byte copies are protected by the acquisition registration. Native
    # source verification and private context construction run without SH.
    thermal = None if prepared.get('thermal') is None else prepare_common_context(
        preparation=prepared['thermal'],
        thermal_inputs=frozen_thermal,
        weather_inputs=weather, guard=guard).to_dict()
    if thermal is not None:
        thermal.pop('preparation'); thermal.pop('weather_inputs')
    return dict(shared=data, weather_inputs=None if weather is None else weather.to_dict(),
        thermal_context=thermal, prepared_at=prepared_at.isoformat())


def _preparation(binding, payload, *, store=None, guard=lambda:None, runtime=None, owner=None):
    raw = canonical(payload)
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError('bounded durable sensitivity inputs required')
    if runtime is not None:
        if store is None:raise ValueError('original sensitivity reference store required')
        from .sensitivity_reference_store import prepare
        return prepare(store,binding,payload,runtime,guard=guard,owner=owner)
    if store is None:
        result = dict(schema=PREPARATION_SCHEMA, binding=binding, original_bytes=len(raw),
            original_sha256=sha256(raw).hexdigest(), gzip_base64=_zip(raw))
    else:
        from .sensitivity_byte_store import archive_bytes
        result = dict(schema=PREPARATION_SCHEMA_V2, binding=binding, original_bytes=len(raw),
            original_sha256=sha256(raw).hexdigest(), storage=archive_bytes(store,raw,guard=guard))
    result['preparation_sha256'] = identity(result)
    return result


def _restore_preparation(value, binding, *, store=None, guard=lambda:None, owner=None, owner_exclusion=None):
    if isinstance(value,dict) and value.get('schema')==PREPARATION_SCHEMA_V3:
        if store is None:raise ValueError('original sensitivity reference store required')
        from .sensitivity_reference_store import restore_preparation
        return restore_preparation(store,value,binding,guard=guard,owner=owner,owner_exclusion=owner_exclusion)
    chunked=isinstance(value,dict) and value.get('schema')==PREPARATION_SCHEMA_V2
    fields=set('schema binding original_bytes original_sha256 preparation_sha256'.split())|({'storage'} if chunked else {'gzip_base64'})
    if (not isinstance(value, dict) or
            set(value) != fields or
            value['schema'] not in (PREPARATION_SCHEMA,PREPARATION_SCHEMA_V2) or value['binding'] != binding or
            type(value['original_bytes']) is not int or not 0 < value['original_bytes'] <= MAX_INPUT_BYTES or
            value['preparation_sha256'] != identity({k:v for k,v in value.items() if k != 'preparation_sha256'})):
        raise ValueError('closed original durable sensitivity preparation required')
    from household.codec import loads
    if chunked:
        if store is None:raise ValueError('original sensitivity byte store required')
        from .sensitivity_byte_store import restore_bytes
        raw=restore_bytes(store,value['storage'],guard=guard)
    else:raw = _unzip(value['gzip_base64'], MAX_INPUT_BYTES)
    if len(raw) != value['original_bytes'] or sha256(raw).hexdigest() != value['original_sha256']:
        raise ValueError('original durable sensitivity input bytes differ')
    payload = loads(raw)
    if canonical(payload) != raw or set(payload) != {'shared','weather_inputs','thermal_context','prepared_at'}:
        raise ValueError('closed original durable sensitivity input payload required')
    return payload


def _contexts(inputs, payload, *, guard):
    from household.cycle_weather import FrozenWeatherInputs
    from .common_native_scenarios import restore_common_context
    from .shared_component_scenarios import prepare_shared_component_context
    data = inputs.to_dict()
    if data != payload['shared']:
        raise ValueError('same actual revalidated durable inputs required')
    weather = None if payload['weather_inputs'] is None else FrozenWeatherInputs(canonical(payload['weather_inputs']))
    thermal = None if payload['thermal_context'] is None else restore_common_context(
        dict(payload['thermal_context'], preparation=data['preparation']['thermal'],
            weather_inputs=payload['weather_inputs']), guard=guard)
    component = None if data['preparation']['energy']['component'] is None else prepare_shared_component_context(
        inputs, weather_inputs=weather, guard=guard)
    return dict(component_context=component, thermal_context=thermal, weather_inputs=weather)


def run(*, state, shared_state_store, enabled=False, publish=False,
        clock=lambda: datetime.now(timezone.utc), guard=lambda: None):
    if type(enabled) is not bool or type(publish) is not bool:
        raise ValueError('explicit shared sensitivity modes required')
    if not enabled:
        return dict(status='disabled', cached=False, automatic_actuation=False)
    from household_cycle_pressure import PublicationHeadroom
    from household.shared_sensitivity_inputs import acquire_shared_inputs, revalidate_shared_inputs, read_registered_inputs, sensitivity_reader
    from household.recorded_sensitivity_inputs import restore_recorded_inputs
    from .shared_scenario_reporting import _runtime, prepare_shared_report, SharedScenarioReport
    from .scenarios import _policy
    from . import scenario_reporting
    started = time.monotonic(); pressure = PublicationHeadroom(); owner=None
    def check():
        if owner is not None: owner.verify()
        guard(); pressure.check()
        if time.monotonic()-started > 90:
            raise TimeoutError('bounded shared sensitivity opportunity elapsed')
    state = Path(state); shared_state_store = Path(shared_state_store)
    if not state.is_absolute() or state.resolve() != state:
        raise ValueError('resolved private sensitivity state required')
    _directory(state)
    import os
    from openhab_runtime_io import SharedScoreLock
    owner_path=state/'production-scenario-worker.lock'
    try: fd=os.open(owner_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    except FileExistsError: pass
    else: os.close(fd)
    with SharedScoreLock(owner_path) as owner:
        check()
        # The original namespace supplies its own frozen policy and source
        # package. Adapters are retained separately in the report runtime.
        policy_path = scenario_reporting.ROOT/'docs/operations/weathernext3-capabilities/scenario-protocol.json'
        # Source policy files can be normally world-readable; use their existing
        # source reader rather than weakening private archive validation.
        from weather_source_files import _read as read_source
        from household.codec import loads
        policy = _policy(loads(read_source(policy_path, 65536, source=True)))
        runtime = _runtime()
        owned = ShadowStore(state) if publish else None
        directory = state/'scenario-reports'
        acquisition = None
        def register(reference):
            nonlocal acquisition
            if not publish: return
            bound=_acquisition_binding(reference,policy,runtime)
            path=directory/('shared-acquisition-'+identity(bound)+'.json')
            try: acquisition=_validate_acquisition(_read(path,16384),binding=bound)
            except FileNotFoundError:
                acquisition=dict(schema=ACQUISITION_SCHEMA,binding=bound,reference=reference,
                    prepared_at=clock().isoformat())
                acquisition['acquisition_sha256']=identity(acquisition)
                _validate_acquisition(acquisition,binding=bound)
                _directory(directory);_write(owned,path,acquisition,check)
                if _read(path,16384)!=acquisition:
                    raise ValueError('durable sensitivity acquisition readback differs')
        inputs = acquire_shared_inputs(shared_state_store, clock_now=clock,
            register_reference=register, guard=check, owner=owner)
        if inputs is None:
            return dict(status='awaiting_fresh_shared_origin', cached=False, automatic_actuation=False)
        if acquisition is not None and inputs.reference!=acquisition['reference']:
            recorded=read_registered_inputs(acquisition['reference'],store=shared_state_store,guard=check,owner=owner)
            inputs=revalidate_shared_inputs(recorded,store=shared_state_store,clock_now=clock,guard=check,owner=owner)
        _original_namespace(inputs, guard=check)
        binding = _binding(inputs, policy, runtime); pin = identity(binding)
        preparation_path = directory/('shared-preparation-'+pin+'.json')
        index_path = directory/('shared-issue-'+pin+'.json')
        try:
            stage = _read(preparation_path) if publish else None
        except FileNotFoundError:
            stage = None
        if stage is None:
            prepared_at = clock() if acquisition is None else instant(acquisition['prepared_at'])
            payload = _capture(inputs, shared_state_store, prepared_at=prepared_at, guard=check, owner=owner)
            if publish:
                stage = _preparation(binding, payload, store=state, guard=check, runtime=runtime, owner=owner)
                _write(owned, preparation_path, stage, check)
                if _read(preparation_path) != stage:
                    raise ValueError('durable sensitivity preparation readback differs')
        else:
            payload = _restore_preparation(stage, binding, store=state, guard=check, owner=owner)
            data = payload['shared']
            recorded = restore_recorded_inputs(data, expected_inputs_id=data['inputs_id'])
            inputs = revalidate_shared_inputs(recorded, store=shared_state_store, clock_now=clock, guard=check, owner=owner)
        if _binding(inputs, policy, runtime) != binding:
            raise ValueError('original durable sensitivity opportunity differs')
        data = inputs.to_dict(); prepared_at = instant(payload['prepared_at'])
        if not instant(data['reference']['acquired_at']) <= prepared_at <= clock() < instant(binding['valid_until']):
            raise ValueError('original durable sensitivity preparation clock differs')
        # Own inputs are now detached and durable. No reader lease spans the
        # numerical alternative evaluations or publication.
        def unchanged():
            check()
            from household.state_publication import read_current
            from household.state_confirmation import read_confirmed_state
            with sensitivity_reader(shared_state_store, guard=check, wait_for_publisher=True) as locked:
                current = read_current(shared_state_store)
                if current is None or current['forecast'] != data['state']['forecast']:
                    raise ValueError('original shared forecast is no longer selected')
                marker, confirmed = read_confirmed_state(shared_state_store, current['state_id'], guard=locked)
                now = clock()
                if confirmed != current or not instant(marker['confirmed_at']) <= now < instant(binding['valid_until']):
                    raise ValueError('current confirmed forecast expired or changed')
            _original_namespace(inputs, guard=check)
            if _runtime() != runtime or read_source(policy_path,65536,source=True) != policy_raw:
                raise ValueError('original sensitivity runtime or policy changed')
        policy_raw = read_source(policy_path,65536,source=True)
        if _policy(loads(policy_raw)) != policy:
            raise ValueError('original sensitivity policy changed during acquisition')
        try:
            index = _read(index_path,32768) if publish else None
        except FileNotFoundError:
            index = None
        if index is None:
            report = prepare_shared_report(inputs, **_contexts(inputs,payload,guard=check),
                policy=policy, prepared_at=prepared_at, guard=check)
        else:
            if (set(index) != {'schema','binding','preparation_sha256','original_report_sha256'} or
                    index['schema'] != ISSUE_SCHEMA or index['binding'] != binding or
                    index['preparation_sha256'] != stage['preparation_sha256']):
                raise ValueError('original shared sensitivity issue differs')
            report = restore_compact(state,index['original_report_sha256'],guard=check,owner=owner)
            if type(report) is not SharedScenarioReport:
                raise ValueError('original direct shared sensitivity report required')
        value = report.to_dict()
        # Verify the issue index cannot bind a different retained report.
        if (value['inputs']['shared'] != payload['shared'] or value['inputs']['prepared_at'] != payload['prepared_at'] or
                value['inputs']['thermal_context'] != payload['thermal_context'] or
                value['inputs']['weather_inputs'] != payload['weather_inputs'] or
                value['inputs']['policy'] != policy or value['runtime'] != runtime):
            raise ValueError('original shared sensitivity report inputs differ')
        unchanged()
        result = dict(status='prepared', report_sha256=value['report_sha256'],
            origin=binding['origin'], valid_until=binding['valid_until'],
            stress_cases=len(value['output']['stress']), joint_status=value['output']['joint_status'],
            reused=index is not None, cached=False, probability_claim=False, automatic_actuation=False)
        if not publish:
            return dict(result,seconds=time.monotonic()-started)
        try:
            preparation_reference=None if stage['schema']!=PREPARATION_SCHEMA_V3 else dict(
                opportunity_id=pin,preparation_sha256=stage['preparation_sha256'])
            archive_compact(state,report.content,parents={},guard=check,owner=owner,
                preparation_reference=preparation_reference)
            _write(owned,index_path,dict(schema=ISSUE_SCHEMA,binding=binding,
                preparation_sha256=stage['preparation_sha256'],original_report_sha256=value['report_sha256']),check)
            unchanged()
            saved = retain_compact(state,report,parents={},clock=clock,guard=check,before_confirm=unchanged,
                reselect_confirmed=True,owner=owner,preparation_reference=preparation_reference)
        except Exception as error:
            return dict(result,status='publication_uncertain',cached=None,reason=type(error).__name__,seconds=time.monotonic()-started)
        return dict(result,status='confirmed' if saved['cached'] else 'original_expired',
            cached=saved['cached'],retained=saved['retained'],reselected=saved.get('reselected',False),seconds=time.monotonic()-started)
