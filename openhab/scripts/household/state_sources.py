"""Adapt already acquired immutable receipts. No OpenHAB/provider connections."""
from .state_fields import normalize_observation,build_household_snapshot,clock
from .codec import identity

# Explicit legacy source meanings. New sensors need a registry entry; they never
# collapse into unqualified global temperature/position fields.
LEGACY_FIELDS={
 'battery_soc':('energy/battery_bank/reported_soc/bms_aggregate','percent'),
 'estimated_load_w':('energy/household/ac_power/inverter_output','W'),
 'air_temperature':('thermal/hallway/air_temperature/sensor_location','degF'),
 'mass_temperature':('thermal/mass_proxy/temperature/sensor_location','degF'),
 'outdoor_temperature':('weather/outdoor/air_temperature/sensor_location','degF')}

def snapshot_from_legacy(snapshot,*,known_at,code_revision=None):
    if identity({k:v for k,v in snapshot.items() if k!='snapshot_id'})!=snapshot.get('snapshot_id'):raise ValueError('original snapshot integrity differs')
    fields=[]
    for domain in snapshot['domains'].values():
        for role,row in domain.items():
            if role not in LEGACY_FIELDS or row.get('evidence') is None:continue
            key,unit=LEGACY_FIELDS[role];ref=row['evidence']
            # Unit boundaries remain those of the historical kernels.
            if row['unit']!=unit:raise ValueError('legacy field unit differs')
            observed=ref.get('observed_at');available=ref.get('available_at')
            if available is None or ref.get('digest') is None or ref.get('valid_until') is None:continue
            source_id=ref['source_id'] if 'source_id' in ref else role
            source_ref=ref['digest']
            spec=dict(key=key,value_type='number',unit=unit,source_id=source_id,source_epoch=ref.get('source_epoch'),
              hardware_epoch=ref.get('hardware_epoch'),mapping_epoch=identity({'binding':'legacy_role_binding/v1','source_identity':ref.get('source_identity'),'source_epoch':ref.get('source_epoch'),'hardware_epoch':ref.get('hardware_epoch')}),transform_version='legacy_receipt/v1',temporal_kind='point',
              max_age_seconds=snapshot['temporal_policy']['max_age_seconds'][role])
            raw=dict(value=row['value'] if observed is not None else None,reason=row['reason'] if observed is not None else 'native_observation_clock_unavailable',observed_at=observed,received_at=ref['received_at'],available_at=available,
              valid_until=ref['valid_until'],source_ref=source_ref,source_id=source_id,evidence_class='native_observation')
            fields.append(normalize_observation(raw,field_spec=spec,available_at=available))
    energy=snapshot['domains'].get('energy',{});bank=energy.get('physical_bank_epoch',{});capacity=energy.get('nominal_bank_kwh',{})
    bank_context={'status':'unavailable','reason':'declared_bank_context_missing'}
    if bank.get('value') is not None and capacity.get('value') is not None and bank.get('reason') is None and capacity.get('reason') is None:
        bank_context=dict(status='declared',epoch_id=bank['value'],nominal_bank_kwh=capacity['value'],source_ref=bank['evidence']['digest'],available_at=bank['evidence']['available_at'])
    return build_household_snapshot(observations=fields,estimates=[],entity_registry={'epoch':'legacy_unmapped'},
      operating_context={'original_snapshot_id':snapshot['snapshot_id'],'bank_configuration':bank_context},as_of=snapshot['as_of'],known_at=known_at,
      temporal_policy={'groups':{}},code_revision=code_revision or snapshot['code_revision'],config_revision=snapshot['config_revision'])
