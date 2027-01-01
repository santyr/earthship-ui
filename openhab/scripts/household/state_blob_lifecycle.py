"""Explicit original-clock contracts for registered payloads in shared blobs."""
from pathlib import Path
from hashlib import sha256
from datetime import timedelta
from .codec import canonical,loads,identity
from .state_fields import clock
from .state_storage import read_private_file
from .state_archive_catalog import signature,MAX_FILE
from .preparation_contract import LEGACY, THERMAL, EXTENDED, FORCING, SUNLIGHT
from .weather_blob_storage import _unpack
from .state_outcome_checkpoint import CHECKPOINT, LEGACY_CHECKPOINT, PAGE, validate_checkpoint, validate_page

BLOB_SCHEMA='earthship-weather-original-blob/v1'
OBSERVATION_ANCHORS={
    'earthship-observation-request/v1':'recorded_at',
    'earthship-observation-request/v2':'recorded_at',
    'earthship-prepared-observation-update/v1':'prepared_at',
    'earthship-observation-predecessor-context/v1':'prepared_at',
}
OUTCOME_ANCHORS={LEGACY_CHECKPOINT:'captured_at',CHECKPOINT:'captured_at',PAGE:'reports[].assessed_at'}
ANCHORS={**{'earthship-frozen-forecast-intake/v'+str(v):'captured_at' for v in (1,2,3)},
         **{'earthship-frozen-cycle-weather-inputs/v'+str(v):'captured_at' for v in (1,2)},
         **{'earthship-forecast-opportunity/v'+str(v):'recorded_at' for v in (1,2)},
         **OBSERVATION_ANCHORS,**OUTCOME_ANCHORS}
# Explicit v3 policies also require complete derived custody. A new
# preparation format must opt in to this clock independently of decoding.
DERIVED_ANCHORS={**dict.fromkeys((LEGACY, THERMAL, EXTENDED, FORCING, SUNLIGHT), 'prepared_at'),
                 **{'earthship-thermal-result-original/v'+str(v):'computed_at' for v in (1,2)}}


def assignment(catalog,row,rules,*,validate):
    path=Path(catalog['store'])/row['path']
    if signature(path)!=row['signature']:raise ValueError('blob lifecycle original changed before read')
    raw=read_private_file(path,MAX_FILE)[0];outer=loads(raw)
    if (signature(path)!=row['signature'] or sha256(raw).hexdigest()!=row['bytes_sha256'] or canonical(outer)!=raw or
            set(outer)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split()) or outer['schema']!=BLOB_SCHEMA):
        raise ValueError('same canonical byte-bound lifecycle blob required')
    payload=_unpack(outer['gzip_base64']);pin=sha256(payload).hexdigest()
    if type(outer['uncompressed_bytes']) is not int or len(payload)!=outer['uncompressed_bytes'] or pin!=outer['bytes_sha256'] or pin!=path.stem:
        raise ValueError('original lifecycle payload bytes differ')
    return payload_assignment(row,rules,payload,validate=validate)


def payload_assignment(row,rules,payload,*,validate):
    """Existing clock contracts over independently byte-verified payload bytes."""
    pin=sha256(payload).hexdigest()
    try:value=loads(payload)
    except ValueError:return None
    schema=value.get('schema') if isinstance(value,dict) else None
    rule=next((r for r in rules if r['payload_schema']==schema),None)
    if rule is None:return None
    if canonical(value)!=payload:raise ValueError('canonical original lifecycle payload required')
    if validate:
        if schema.startswith('earthship-frozen-forecast-intake/'):
            from .source_handoff import FrozenForecastIntake
            FrozenForecastIntake(payload)
        elif schema.startswith('earthship-frozen-cycle-weather-inputs/'):
            from .frozen_weather import FrozenWeatherInputs
            FrozenWeatherInputs(payload)
        elif schema in OBSERVATION_ANCHORS:
            _validate_observation_payload(schema,payload,value)
        elif schema in (LEGACY_CHECKPOINT,CHECKPOINT):
            validate_checkpoint(value)
        elif schema!=PAGE:
            from .forecast_opportunity import validate as validate_opportunity
            validate_opportunity(value)
    anchor=ANCHORS[schema]
    try:
        if schema==PAGE:
            at=max((report['assessed_at'] for report in validate_page(value)['reports']),key=clock)
        else:
            at=value[anchor]
        until=(clock(at)+timedelta(seconds=rule['minimum_retention_seconds'])).isoformat()
    except (KeyError,TypeError,OverflowError) as error:
        raise ValueError('original representable payload clock required') from error
    return dict(object_id=row['id'],original_bytes_sha256=row['bytes_sha256'],rule_id=identity(rule),
        payload_schema=schema,payload_bytes_sha256=pin,anchor_field='payload.'+anchor,anchor_at=at,retain_until=until)


def _validate_observation_payload(schema,payload,value):
    if schema in ('earthship-observation-request/v1','earthship-observation-request/v2'):
        from .observation_request import validate
        validate(value)
    elif schema=='earthship-prepared-observation-update/v1':
        from .observation_update import PreparedObservationUpdate
        PreparedObservationUpdate(payload)
    else:
        from .observation_predecessor import PredecessorContext
        PredecessorContext(payload)
