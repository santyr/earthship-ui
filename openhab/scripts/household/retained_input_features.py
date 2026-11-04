"""Predictive receiver context from immutable original input bytes.

This creates neither a history fact nor a measured label. Interpretation time
is retained separately from the original raw source's availability and expiry.
"""
from .codec import identity
from .state_fields import restore_shared_snapshot,clock
from .state_sources import LEGACY_FIELDS
from .receiver_temperature_context import bind_receiver_temperature_context

ROLE_BINDINGS={'air':'air_temperature','mass_proxy':'mass_temperature','outdoor':'outdoor_temperature'}
REGISTRY='retained_receiver_temperature_context/v1'

def build_retained_receiver_features(*,snapshot,original_snapshot,roles,origin,known_at,interpreted_at):
    if (not isinstance(roles,list) or len(roles)>3 or len(set(roles))!=len(roles)
            or any(r not in ROLE_BINDINGS for r in roles)):
        raise ValueError('distinct registered receiver-context roles required')
    original=restore_shared_snapshot(snapshot).to_dict()
    t,k,entered=clock(origin),clock(known_at),clock(interpreted_at)
    if (k>t or clock(original['known_at'])>k or clock(original['as_of'])>t or entered<k):
        raise ValueError('original input, reconstruction and information clocks differ')
    bound=bind_receiver_temperature_context(original,original_snapshot=original_snapshot).to_dict()
    values={};epochs={}
    for role in roles:
        key=LEGACY_FIELDS[ROLE_BINDINGS[role]][0].rsplit('/',1)[0]+'/receiver_proxy'
        f=bound['fields'].get(key);reason='receiver_context_not_in_original' if f is None else f['reason']
        if f is not None:
            if f['kind']!='derived_estimate' or f['unit']!='degF':raise ValueError('typed original receiver proxy required')
            if f['available_at'] is not None and clock(f['available_at'])>k:reason='original_context_not_known'
            elif f['observed_at'] is not None and clock(f['observed_at'])>t:reason='original_context_future'
            elif f['valid_until'] is not None and (clock(f['valid_until'])<=t or
                    f['observed_at'] is not None and (t-clock(f['observed_at'])).total_seconds()>f['max_age_seconds']):reason='original_context_expired'
        epochs[role]=[] if f is None else [identity({n:f[n] for n in ('source_epoch','hardware_epoch','mapping_epoch','transform_version')})]
        values[role]=dict(key=key,value=None if reason else f['value'],unit='degF',reason=reason,
            kind='derived_estimate',contains_estimate=True,physical_observed_at=None,
            receiver_observed_at=None if f is None else f['observed_at'],
            source_available_at=None if f is None else f['available_at'],
            source_valid_until=None if f is None else f['valid_until'],
            source_ref=None if f is None else f['source_ref'],source_epoch=None if f is None else f['source_epoch'],
            clock_basis='receiver_first_observation_not_sensor_measurement')
    body=dict(schema='earthship-retained-receiver-features/v1',registry=REGISTRY,
        snapshot_id=original['snapshot_id'],context_snapshot_id=bound['snapshot_id'],
        original_snapshot_id=original_snapshot['snapshot_id'],origin=origin,known_at=known_at,
        interpreted_at=interpreted_at,values=values,source_epochs=epochs,
        cohort_id=identity(dict(registry=REGISTRY,roles=sorted(roles),source_epochs=epochs)),
        classification='as_known_reconstruction_from_retained_input',
        as_served=False,history_fact_created=False,physical_measurement_clock_inferred=False,automatic_actuation=False)
    return {**body,'feature_set_id':identity(body)}
