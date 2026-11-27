"""Restore validation context for retained thermal outputs; never run inference.

No missing retention or delivery receipt is synthesized. The reconstructed
context must reproduce the retained capture and thermal content identities.
"""
from hashlib import sha256
from . import thermal_inputs
from .codec import canonical, loads, identity
from .state_fields import clock
from .thermal_inputs import (FrozenThermalInputs, MAX_BYTES,
    THERMAL_PREPARATION_SCHEMA, THERMAL_PREPARATION_SCHEMA_V3, validate_thermal_preparation)

SCHEMAS={'earthship-thermal-result-original/v1','earthship-thermal-result-original/v2'}
FIELDS=set('schema input_capsule_sha256 thermal_id inputs_id input_snapshot_id source_receipt_sha256 '
           'execution_runtime capture_sha256 issued_at capture_published_at computed_at output automatic_actuation'.split())


def restore_thermal_result_original(value,*,frozen,weather=None):
    try:return _restore(value,frozen,weather)
    except (KeyError,TypeError,AttributeError,IndexError) as error:
        raise ValueError('malformed original thermal result context') from error


def _origin_binding(frozen,data):
    derive=getattr(thermal_inputs,'original_thermal_origin_binding',None)
    if derive is not None:return derive(frozen)

    # Older immutable runtimes validate this binding inline. Reconstruct
    # their original receipt here and let their validator check it below.
    from thermal_model.installed_shade_raw_score_sources import ORIGIN_SCHEMA
    proof=data['inputs']['origin_temperatures']
    paths=data['inputs']['native_source_paths']
    binding=dict(schema=ORIGIN_SCHEMA.removesuffix('/v1')+'/v2',
        origin_temperatures_sha256=sha256(canonical(proof)).hexdigest(),
        issue_at=clock(data['issue']).isoformat(),assessed_at=clock(proof['assessed_at']).isoformat(),
        query_sources=paths,release_authority=False)
    if data['source_profile']=='segmented-v1':
        from weather_temperature_segmented_binding import SCHEMA
        raw=frozen.original_sources()[paths['air']]
        binding.update(schema=SCHEMA,source_manifest_sha256=sha256(raw).hexdigest(),
                       context_sha256=loads(raw)['context_sha256'])
    return binding


def _restore(value,frozen,weather):
    raw=canonical(value)
    if len(raw)>MAX_BYTES:raise ValueError('bounded retained thermal result required')
    value=loads(raw);common=value.get('schema')=='earthship-thermal-result-original/v2'
    if (value.get('schema') not in SCHEMAS or set(value)!=(FIELDS|{'weather_parent','weather_input_retention'} if common else FIELDS) or
            value['automatic_actuation'] is not False or type(frozen) is not FrozenThermalInputs or
            value['input_capsule_sha256']!=sha256(frozen.content).hexdigest() or not common and weather is not None):
        raise ValueError('closed retained thermal result and same original inputs required')
    import native_thermal_forecast as native
    data=frozen.to_dict();segmented=data['source_profile']=='segmented-v1';conditioned=data['weather_conditioning'] is not None
    if common:
        from .common_thermal_weather import CAPTURE_SCHEMA
        schema=CAPTURE_SCHEMA
    else:
        schema=(native.SEGMENTED_CONDITIONED_CAPTURE_SCHEMA if conditioned else native.SEGMENTED_CAPTURE_SCHEMA) if segmented else (native.CONDITIONED_CAPTURE_SCHEMA if conditioned else native.CAPTURE_SCHEMA)
    capture=dict(schema=schema,issued_at=value['issued_at'],inputs_available_at=data['inputs_available_by'],
        published_at=value['capture_published_at'],candidate=data['model_original']['candidate'],inputs=data['inputs'],
        native_origin_binding=_origin_binding(frozen,data),geometry=data['geometry'],
        geometry_series_sha256=data['geometry']['series_sha256'],output=value['output'],monitoring_report=data['monitoring_report'])
    if common:capture['weather_parent']=value['weather_parent']
    elif conditioned:capture['weather_conditioning']=data['weather_conditioning']
    capture['capture_sha256']=identity(capture)
    if capture['capture_sha256']!=value['capture_sha256']:raise ValueError('original thermal capture identity differs')
    restored=dict(schema=THERMAL_PREPARATION_SCHEMA_V3 if common else THERMAL_PREPARATION_SCHEMA,
        inputs_id=value['inputs_id'],input_snapshot_id=value['input_snapshot_id'],source_receipt_sha256=value['source_receipt_sha256'],
        execution_runtime=value['execution_runtime'],capture=capture,computed_at=value['computed_at'],automatic_actuation=False)
    restored['thermal_id']=identity(restored)
    if restored['thermal_id']!=value['thermal_id']:raise ValueError('original thermal result identity differs')
    validate_thermal_preparation(restored,frozen,weather=weather)
    from .weather_originals import _thermal_result_payload,validate_input_retention
    reference=value.get('weather_input_retention')
    if common:validate_input_retention(reference,weather)
    if _thermal_result_payload(restored,value['input_capsule_sha256'],weather_retention=reference)!=value:
        raise ValueError('exact retained thermal payload roundtrip required')
    return restored
