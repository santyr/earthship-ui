"""Typed receiver proxies from already qualified original snapshot evidence.

No acquisition or inference. A receiver clock never becomes the unavailable
sensor measurement clock. Physical temperature fields remain unchanged.
"""
from .codec import canonical, identity
from .state_fields import (restore_shared_snapshot, normalize_observation,
                           build_household_snapshot, clock)
from .state_sources import LEGACY_FIELDS


BINDING = 'earthship-receiver-temperature-context/v1'
ROLE_STREAMS = {'air_temperature':'indoor', 'mass_temperature':'north_wall',
                'outdoor_temperature':'outdoor'}


def bind_receiver_temperature_context(snapshot, *, original_snapshot):
    base = restore_shared_snapshot(snapshot)
    value = base.to_dict()
    original = original_snapshot
    if (not isinstance(original, dict) or original.get('snapshot_id') !=
            identity({k:v for k,v in original.items() if k!='snapshot_id'}) or
            value['operating_context'].get('original_snapshot_id') != original['snapshot_id']):
        raise ValueError('same immutable original snapshot required for receiver context')
    fields, metadata = {}, {}
    for role, stream in ROLE_STREAMS.items():
        domain = 'weather' if role=='outdoor_temperature' else 'thermal'
        row = original['domains'].get(domain, {}).get(role)
        if row is None:
            continue
        ref = row.get('evidence')
        # Already physical observations keep their existing sole field owner.
        # Unknown mappings cannot be guessed from a role label or Item name.
        source = 'Weather_Temperature_Evidence_JSON:'+stream
        if (ref is None or ref.get('observed_at') is not None or
                ref.get('source_identity') != source):
            continue
        key, unit = LEGACY_FIELDS[role]
        key = key.rsplit('/',1)[0]+'/receiver_proxy'
        if row['unit'] != unit:
            raise ValueError('original receiver temperature unit differs')
        maximum = original['temporal_policy']['max_age_seconds'][role]
        if ref.get('received_at') is not None and ref.get('valid_until') is not None:
            lifetime = (clock(ref['valid_until'])-clock(ref['received_at'])).total_seconds()
            if not 0 < lifetime <= maximum:
                raise ValueError('original receiver validity must not be extended')
        mapping = identity(dict(binding=BINDING, key=key, source_id=source,
            source_epoch=ref.get('source_epoch'), hardware_epoch=ref.get('hardware_epoch'),
            clock_basis='receiver_first_observation'))
        spec = dict(key=key, kind='derived_estimate', value_type='number', unit=unit,
            source_id=source, source_epoch=ref.get('source_epoch'),
            hardware_epoch=ref.get('hardware_epoch'), mapping_epoch=mapping,
            transform_version='identity/v1', temporal_kind='point', max_age_seconds=maximum)
        reason = row['reason']
        if reason is None and ref.get('quality') != 'qualified':
            reason = 'receiver_context_unqualified'
        if reason is None and (ref.get('source_epoch') is None or ref.get('hardware_epoch') is None):
            reason = 'receiver_epoch_unknown'
        if reason is None and any(ref.get(name) is None for name in ('received_at','available_at','valid_until','digest')):
            reason = 'receiver_clock_or_source_unavailable'
        raw = dict(value=row['value'] if reason is None else None, reason=reason,
            observed_at=ref.get('received_at'), received_at=ref.get('received_at'),
            valid_until=ref.get('valid_until'), source_ref=ref.get('digest'), source_id=source,
            dependencies=[original['snapshot_id'], *([] if ref.get('digest') is None else [ref['digest']])])
        fields[key] = normalize_observation(raw, field_spec=spec, available_at=ref.get('available_at'))
        metadata[key] = dict(source_id=source, original_source_ref=ref.get('digest'),
            physical_observed_at=None, receiver_observed_at=ref.get('received_at'),
            mapping_epoch=mapping)
    if not fields:
        return base
    context = dict(schema=BINDING, clock_basis='receiver_first_observation',
        physical_measurement_clock_inferred=False, fields=metadata)
    prior = value['operating_context'].get('receiver_temperature_context')
    if any(key in value['fields'] for key in fields) and prior != context:
        raise ValueError('existing receiver context has another owner or original')
    operating = dict(value['operating_context'], receiver_temperature_context=context)
    return build_household_snapshot(
        observations=[f for key,f in value['fields'].items() if key not in fields]+list(fields.values()),
        estimates=[], entity_registry=value['entity_registry'], operating_context=operating,
        as_of=value['as_of'], known_at=value['known_at'], temporal_policy=value['temporal_policy'],
        code_revision=value['code_revision'], config_revision=value['config_revision'])
