"""Retained independent numerical results; validation never runs inference.

These share the existing content-addressed blob bucket, quota and writer lock.
The input capsule remains a separate pre-issue original. Hashes identify these
records; only the existing qualified writer grants publication authority.
"""
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST

from . import preparation_contract as contract

SCHEMA, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5 = contract.VERSIONS
FIELDS = contract.FIELDS
STATUS='forecast_original'
MAX_BYTES=16*1024**2
QUALIFICATION_FIELDS=set('schema inputs_id input_retention handoff_id source_receipt_sha256 decoded_snapshot_id runtime_manifest qualified_at original_replay automatic_actuation qualification_id'.split())


def original_pin(value):return sha256(canonical(value)).hexdigest()


def validate_original(value,frozen,*,store=None,thermal_inputs=None,weather_inputs=None):
    try:return _validate_original(value,frozen,store=store,thermal_inputs=thermal_inputs,weather_inputs=weather_inputs)
    except (KeyError,TypeError,AttributeError,IndexError) as error:
        raise ValueError('malformed independent forecast original') from error


def _validate_original(value,frozen,*,store=None,thermal_inputs=None,weather_inputs=None):
    from .source_handoff import FrozenForecastIntake
    from .weather_originals import _validate_input_retention
    fields = contract.fields_for(value)
    if (set(value)!=fields or
            value['automatic_actuation'] is not False or len(canonical(value))>MAX_BYTES or
            value['preparation_id']!=identity({k:v for k,v in value.items() if k!='preparation_id'}) or
            not isinstance(frozen,FrozenForecastIntake)):
        raise ValueError('closed original independent preparation required')
    if 'projection_contract' in fields:
        from .state_cycle import THERMAL_FORCING_PROJECTION
        if value['projection_contract']!=THERMAL_FORCING_PROJECTION:raise ValueError('original forcing projection contract differs')
    data=frozen.to_dict();source=data['handoff']['sources'];q=value['source_qualification']
    if (('thermal' in fields)!=(data['schema'] in ('earthship-frozen-forecast-intake/v2','earthship-frozen-forecast-intake/v3')) or
            'extended_pv' in fields and data['schema']!='earthship-frozen-forecast-intake/v3'):
        raise ValueError('original input and numerical preparation versions differ')
    runtime=value['runtime_manifest']
    if (not isinstance(runtime,dict) or not 1<=len(runtime)<=4096 or
            any(not isinstance(k,str) or not isinstance(v,str) or not DIGEST.fullmatch(v) for k,v in runtime.items())):
        raise ValueError('original independent numerical runtime required')
    _validate_input_retention(value['input_retention'],frozen,schema='earthship-retained-forecast-inputs/v1')
    if (value['inputs_id']!=data['inputs_id'] or not isinstance(q,dict) or set(q)!=QUALIFICATION_FIELDS or
            q['schema']!='earthship-qualified-forecast-intake/v1' or q['automatic_actuation'] is not False or
            q['qualification_id']!=identity({k:v for k,v in q.items() if k!='qualification_id'}) or
            q['inputs_id']!=data['inputs_id'] or q['input_retention']!=value['input_retention'] or
            q['handoff_id']!=data['handoff']['handoff_id'] or
            q['source_receipt_sha256']!=source['power_receipt']['receipt_sha256'] or
            not DIGEST.fullmatch(q['decoded_snapshot_id']) or
            q['runtime_manifest']!=source['power_receipt']['runtime_manifest'] or
            not clock(data['captured_at'])<=clock(q['qualified_at'])<=clock(value['prepared_at'])):
        raise ValueError('original source qualification differs')
    private=value['energy_snapshot']
    snapshot = _restore_energy(value, data)
    energy=value['energy'];selection=data['component_selection'];load=source['ac_load_source']
    if selection is not None and selection['runtime_manifest']!=runtime:raise ValueError('captured component and coordinator runtimes differ')
    model_selection=identity(dict(profile=loads(selection['profile_raw']),calibration=loads(selection['model_raw'])) if selection is not None else
        dict(component_owner='unavailable',load_source_id=None if load is None else load.get('source_sha256')))
    if (energy['model_selection_id']!=model_selection or energy['original_native_forecast_id']!=data['native_forecast']['forecast_sha256'] or
            energy['load_source_id']!=(None if load is None else load.get('source_sha256')) or
            not clock(q['qualified_at'])<=clock(private['created_at'])<=clock(energy['assembled_at'])<=clock(value['prepared_at'])):
        raise ValueError('original selected numerical lineage differs')
    status=value['weather_status'];weather=value['weather']
    if (set(status)!={'attempted','available','reason'} or type(status['attempted']) is not bool or
            type(status['available']) is not bool or status['attempted']!=(data['weather_retention'] is not None) or
            status['available']!=(weather is not None) or status['available']!=(status['reason'] is None) or
            (value['weather_evidence_id'] is not None)!=(weather is not None) or
            weather is not None and not DIGEST.fullmatch(value['weather_evidence_id'])):
        raise ValueError('original weather preparation status differs')
    thermal=value.get('thermal');thermal_status=value.get('thermal_status')
    if 'thermal' in fields:
        from .weather_originals import read_thermal_inputs,read_weather_inputs
        if (not isinstance(thermal_status,dict) or set(thermal_status)!={'attempted','available','reason'} or
                type(thermal_status['attempted']) is not bool or type(thermal_status['available']) is not bool or
                thermal_status['attempted']!=(data.get('thermal_retention') is not None) or
                thermal_status['available']!=(thermal is not None) or thermal_status['available']!=(thermal_status['reason'] is None)):
            raise ValueError('original thermal preparation status differs')
        if data.get('thermal_retention') is not None:
            if thermal_inputs is None:
                if store is None:raise ValueError('original retained thermal input custody required')
                thermal_inputs=read_thermal_inputs(store,data['thermal_retention'])
            if data['weather_retention'] is not None and weather_inputs is None:
                if store is None:raise ValueError('original weather input custody required for thermal lineage')
                weather_inputs=read_weather_inputs(store,data['weather_retention'])
            frozen.validate_thermal(thermal_inputs,weather_inputs)
        if thermal is not None:
            from .thermal_inputs import validate_thermal_preparation
            validate_thermal_preparation(thermal,thermal_inputs,weather=weather_inputs)
            if thermal.get('handoff') is not None:
                if store is None:raise ValueError('actual original thermal handoff store required')
                from .weather_originals import read_thermal_result_handoff
                read_thermal_result_handoff(store,thermal)
            if not clock(q['qualified_at'])<=clock(thermal['capture']['published_at'])<=clock(thermal['computed_at'])<=clock(value['prepared_at']):
                raise ValueError('original thermal qualification/completion chronology differs')
    extension=value.get('extended_pv');extension_status=value.get('extended_pv_status')
    if 'extended_pv' in fields:
        if (not isinstance(extension_status,dict) or set(extension_status)!={'available','reason'} or
                type(extension_status['available']) is not bool or extension_status['available']!=(extension is not None) or
                extension_status['available']!=(extension_status['reason'] is None)):
            raise ValueError('original independent extension status differs')
        if extension is not None:
            from .weather_originals import read_weather_inputs
            from .independent_extended_pv import validate as validate_extension
            if weather_inputs is None:
                if store is None:raise ValueError('original retained extended weather required')
                weather_inputs=read_weather_inputs(store,data['weather_retention'])
            validate_extension(extension,frozen=frozen,weather=weather_inputs,energy=energy,store=store,weather_evidence_id=value['weather_evidence_id'])
            if clock(extension['output']['computed_at'])>clock(value['prepared_at']):raise ValueError('independent extension completed after root preparation')
    return _project(value, data, snapshot)


def _restore_energy(value, data):
    from .energy_source_snapshot import bind_independent_energy_snapshot
    from .energy_configuration import PreparedEnergyConfiguration

    source = data['handoff']['sources']
    snapshot = bind_independent_energy_snapshot(
        source_receipt=source['power_receipt'],
        energy_configuration=PreparedEnergyConfiguration(canonical(source['energy_configuration'])),
        issue=source['issue'], created_at=value['energy_snapshot']['created_at'],
        code_revision=data['input_snapshot']['code_revision'])
    if snapshot.to_dict() != value['energy_snapshot']:
        raise ValueError('original independent energy interpretation differs')
    return snapshot


def _project(value, data, snapshot):
    """Use the same versioned fields for the original reader and later proof verification."""
    from .state_cycle import bundle_from_independent_energy

    return bundle_from_independent_energy(
        snapshot=data['input_snapshot'], energy_snapshot=snapshot, energy=value['energy'],
        available_at=value['prepared_at'], weather_view=value['weather'],
        thermal=value.get('thermal'), thermal_status=value.get('thermal_status'),
        extended_pv=value.get('extended_pv'), extended_pv_status=value.get('extended_pv_status'),
        projection_contract=value.get('projection_contract'),
        sunlight=value.get('sunlight'), expect_sunlight='sunlight' in value)


def rebind_proven_bundle_id(value, inputs):
    """Recheck a worker proof against its retained preparation and intake bytes.

    This returns only the identity for comparison. It assumes separate original
    custody checks and grants no publication, selection or lifetime.
    """
    if (not contract.identifies_preparation(value) or value['automatic_actuation'] is not False
            or value['inputs_id'] != inputs['inputs_id']
            or value['preparation_id'] != identity({k: v for k, v in value.items() if k != 'preparation_id'})):
        raise ValueError('identified forecast preparation and original input required')
    bundle = _project(value, inputs, _restore_energy(value, inputs))
    return _identified_draft(value, bundle)['bundle_id']


def _identified_draft(value,bundle):
    # This only identifies an expected projection. The writer must independently
    # reconstruct it from the original preparation and retained inputs.
    from .forecast_contracts import seal_bundle
    draft={k:v for k,v in bundle.items() if k!='bundle_id'}
    draft['selection_id']=original_pin(value)
    draft['component_status']={**bundle['component_status'],STATUS:dict(available=True,reason=None)}
    return seal_bundle(draft)


def original_bundle(value,frozen,**originals):
    return _identified_draft(value,validate_original(value,frozen,**originals))


def encode_original(value,frozen,*,expected_bundle=None,**originals):
    from .weather_blob_storage import _pack
    # Derive the compared bundle and encoded original with one full validation.
    # No caller-supplied validation result is trusted or cached.
    if expected_bundle is None:validate_original(value,frozen,**originals)
    elif original_bundle(value,frozen,**originals)!=expected_bundle:
        raise ValueError('numerical original differs from publication')
    raw=canonical(value);pin=sha256(raw).hexdigest()
    blob=canonical(dict(schema='earthship-weather-original-blob/v1',bytes_sha256=pin,
        uncompressed_bytes=len(raw),gzip_base64=_pack(raw)))
    if len(blob)>MAX_BYTES:raise ValueError('bounded independent numerical original required')
    return pin,blob


def read_original(store,bundle):
    return read_original_with_inputs(store,bundle)[0]


def read_original_with_inputs(store,bundle):
    """Validate the published bundle and return its exact preparation and intake."""
    _validate_retained_bundle(bundle)
    preparation, frozen, _ = _read_preparation_original(store,bundle['selection_id'],expected_bundle=bundle)
    return preparation, frozen


def _validate_retained_bundle(bundle):
    from .forecast_contracts import validate_forecast_bundle
    validate_forecast_bundle(bundle)
    if bundle['component_status'].get(STATUS)!=dict(available=True,reason=None):raise ValueError('retained independent forecast marker required')


def read_advice_snapshot(store,bundle):
    """Read the input for draft advice. Publication revalidates the full original and snapshot."""
    from .weather_originals import read_forecast_inputs

    _validate_retained_bundle(bundle)
    original=_read_preparation_blob(store,bundle['selection_id'])
    frozen=read_forecast_inputs(store,original['input_retention'])
    snapshot=frozen.to_dict()['input_snapshot']
    if snapshot['snapshot_id']!=bundle['input_snapshot_id']:
        raise ValueError('retained advice forecast snapshot differs')
    return snapshot


def read_preparation_original(store,pin):
    """Validate one private retained preparation without a public-root selection.

    Return its literal value, original inputs and derived bundle in one full
    validation pass. This does not select a model, publish or renew clocks.
    """
    return _read_preparation_original(store,pin)


def _read_preparation_blob(store,pin):
    from .weather_originals import read_weather_blob
    from .weather_blob_storage import _unpack
    if not isinstance(pin,str) or not DIGEST.fullmatch(pin):raise ValueError('original numerical byte identity required')
    blob=loads(read_weather_blob(store,pin,MAX_BYTES))
    if (set(blob)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split()) or
            blob['schema']!='earthship-weather-original-blob/v1' or blob['bytes_sha256']!=pin):raise ValueError('original numerical blob differs')
    raw=_unpack(blob['gzip_base64'])
    if len(raw)!=blob['uncompressed_bytes'] or sha256(raw).hexdigest()!=pin:raise ValueError('original numerical bytes differ')
    value=loads(raw)
    if canonical(value)!=raw:raise ValueError('canonical independent numerical original required')
    return value


def _read_preparation_original(store,pin,*,expected_bundle=None):
    from .weather_originals import read_forecast_inputs

    value=_read_preparation_blob(store,pin)
    frozen=read_forecast_inputs(store,value['input_retention'])
    bundle=original_bundle(value,frozen,store=store)
    if expected_bundle is not None and bundle!=expected_bundle:raise ValueError('original independent forecast bundle differs')
    if value['weather'] is not None:
        from .weather_originals import read_weather_original
        weather=read_weather_original(store,value['weather'])
        if weather['evidence_id']!=value['weather_evidence_id']:raise ValueError('original weather preparation differs')
    return value,frozen,bundle


def replay_original(value,frozen,*,weather_evidence=None,weather_inputs=None,thermal_inputs=None,thermal_model=None,store=None,guard=lambda:None):
    """Explicit cold numerical replay, outside every operational cache.

    Original completion clocks are validated as recorded metadata. They are not
    manufactured as new observations of this replay's execution. All remaining
    energy fields, nested numerical identities and optional weather production
    must match exactly, including unavailable-domain results.
    """
    from weather_learning.production_pv_runtime import ComponentOwner,runtime_manifest
    from .energy_source_snapshot import bind_independent_energy_snapshot
    from .energy_configuration import PreparedEnergyConfiguration
    from .forecast_graph import ForecastOpportunity
    from household_component_energy import project_independent_inputs
    from .weather_originals import replay_weather_original
    from .frozen_weather import FrozenWeatherInputs
    validate_original(value,frozen,store=store,thermal_inputs=thermal_inputs,weather_inputs=weather_inputs);guard()
    if value['runtime_manifest']!=runtime_manifest():raise ValueError('original independent runtime required for cold replay')
    data=frozen.to_dict();source=data['handoff']['sources'];original=value['energy']
    weather=None
    if data['weather_retention'] is not None:
        weather=weather_inputs
        if weather is None and weather_evidence is not None:weather=FrozenWeatherInputs(canonical(weather_evidence['frozen_inputs']))
        if weather is None and store is not None:
            from .weather_originals import read_weather_inputs
            guard();weather=read_weather_inputs(store,data['weather_retention']);guard()
        if weather is None:raise ValueError('original weather input custody required for replay')
        frozen.validate_weather(weather)
    native=data['native_forecast'] if weather is None else weather.to_dict()['native_forecast']
    snapshot=bind_independent_energy_snapshot(source_receipt=source['power_receipt'],
        energy_configuration=PreparedEnergyConfiguration(canonical(source['energy_configuration'])),
        issue=source['issue'],created_at=value['energy_snapshot']['created_at'],code_revision=data['input_snapshot']['code_revision'])
    at=clock(original['assembled_at']);common=ForecastOpportunity(clock=lambda:at,guard=guard)
    owner=None if data['component_selection'] is None else ComponentOwner.for_replay(frozen,clock=lambda:at,guard=guard)
    actual=project_independent_inputs(owner,snapshot=snapshot,forecast=native,positions=frozen.positions(weather),
        topology_source=source['load_topology_source'],load_source=source['ac_load_source'],
        now=clock(value['energy_snapshot']['created_at']),publication_owner=common)
    metadata={'receipt_sha256','numerical_completed_at'}
    if canonical({k:v for k,v in actual.items() if k not in metadata})!=canonical({k:v for k,v in original.items() if k not in metadata}):
        raise ValueError('original independent energy numerical replay differs')
    if value.get('sunlight') is not None:
        from .solar_selection import prepare
        light = value['sunlight']
        if not owner or canonical(prepare(owner.solar, actual, light['configuration'], guard=guard)) != canonical(light):
            raise ValueError('original site resource or solar heat replay differs')
    if value['weather'] is not None:
        if weather_evidence is None or weather_evidence['evidence_id']!=value['weather_evidence_id']:
            raise ValueError('original selected weather evidence required for replay')
        replay_weather_original(weather_evidence,value['weather'],guard=guard)
    if value.get('thermal') is not None:
        from .weather_originals import read_thermal_inputs
        from .thermal_inputs import serving_model_for_inputs,replay_thermal_preparation
        if thermal_inputs is None:
            if store is None:raise ValueError('original thermal replay custody required')
            thermal_inputs=read_thermal_inputs(store,data['thermal_retention'],guard=guard)
        if thermal_model is None:thermal_model=serving_model_for_inputs(thermal_inputs,assessed_at=clock(value['prepared_at']),guard=guard)
        replay_thermal_preparation(value['thermal'],thermal_inputs,model=thermal_model,weather=weather,guard=guard)
    if value.get('extended_pv') is not None:
        from .independent_extended_pv import replay as replay_extension
        replay_extension(value['extended_pv'],frozen=frozen,weather=weather,energy=value['energy'],store=store,
            weather_evidence_id=value['weather_evidence_id'],guard=guard)
    guard()
    return dict(schema='earthship-independent-forecast-replay/v1',preparation_id=value['preparation_id'],
        original_energy_receipt_sha256=original['receipt_sha256'],numerical_values_identical=True,
        original_completion_clocks_validated=True,replay_completion_clocks_substituted=False,
        independent_cache=True,automatic_actuation=False)
