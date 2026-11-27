"""Adapt already acquired immutable receipts. No OpenHAB/provider connections."""
from .state_fields import normalize_observation,build_household_snapshot,clock
from .codec import identity

# Explicit legacy source meanings. New sensors need a registry entry; they never
# collapse into unqualified global temperature/position fields.
LEGACY_FIELDS={
 'battery_soc':('energy/battery_bank/reported_soc/bms_aggregate','percent'),
 'battery_power_w':('energy/battery_bank/dc_power/terminal','W'),
 'estimated_load_w':('energy/household/ac_power/inverter_output','W'),
 'air_temperature':('thermal/hallway/air_temperature/sensor_location','degF'),
 'mass_temperature':('thermal/mass_proxy/temperature/sensor_location','degF'),
 'outdoor_temperature':('weather/outdoor/air_temperature/sensor_location','degF')}

def snapshot_from_legacy(snapshot,*,known_at,code_revision=None,include_unavailable=False,source_only=False,retain_incomplete_sources=False):
    if type(retain_incomplete_sources) is not bool or retain_incomplete_sources and not include_unavailable:
        raise ValueError('explicit unavailable-source retention required')
    if identity({k:v for k,v in snapshot.items() if k!='snapshot_id'})!=snapshot.get('snapshot_id'):raise ValueError('original snapshot integrity differs')
    fields=[]
    bindings=dict(LEGACY_FIELDS)
    if source_only:
        bindings.update(pv_input_power_w=('energy/charge_controller/dc_input_power/input_terminal','W'),
            pv_output_power_w=('energy/charge_controller/dc_output_power/output_terminal','W'),
            inverter_output_w=('energy/inverter/ac_power/output_terminal','W'))
    for domain in snapshot['domains'].values():
        for role,row in domain.items():
            if role not in bindings:continue
            key,unit=bindings[role];ref=row.get('evidence')
            if ref is None:
                ages=snapshot['temporal_policy']['max_age_seconds']
                if not include_unavailable or role not in ages:continue
                spec=dict(key=key,value_type='number',unit=unit,source_id=role,source_epoch=None,hardware_epoch=None,
                    mapping_epoch=identity({'binding':'legacy_unavailable_role_binding/v1','role':role,'key':key,'unit':unit}),
                    transform_version='legacy_receipt/v1',temporal_kind='point',max_age_seconds=ages[role])
                fields.append(normalize_observation(dict(value=None,reason=row.get('reason') or 'source_evidence_unavailable',
                    source_id=role,source_ref=None,observed_at=None,received_at=None,valid_until=None),field_spec=spec,available_at=None))
                continue
            # Unit boundaries remain those of the historical kernels.
            if row['unit']!=unit:raise ValueError('legacy field unit differs')
            observed=ref.get('observed_at');available=ref.get('available_at')
            if available is None or ref.get('digest') is None or ref.get('valid_until') is None:
                if not retain_incomplete_sources:continue
                source_id=ref.get('source_id',role)
                spec=dict(key=key,value_type='number',unit=unit,source_id=source_id,source_epoch=ref.get('source_epoch'),
                    hardware_epoch=ref.get('hardware_epoch'),mapping_epoch=identity({'binding':'legacy_role_binding/v1',
                    'source_identity':ref.get('source_identity'),'source_epoch':ref.get('source_epoch'),'hardware_epoch':ref.get('hardware_epoch')}),
                    transform_version='legacy_receipt/v1',temporal_kind='point',max_age_seconds=snapshot['temporal_policy']['max_age_seconds'][role])
                fields.append(normalize_observation(dict(value=None,reason=row.get('reason') or 'native_clock_or_source_unavailable',
                    observed_at=observed,received_at=ref.get('received_at'),valid_until=ref.get('valid_until'),
                    source_ref=ref.get('digest'),source_id=source_id),field_spec=spec,available_at=available))
                continue
            source_id=ref['source_id'] if 'source_id' in ref else role
            source_ref=ref['digest']
            spec=dict(key=key,value_type='number',unit=unit,source_id=source_id,source_epoch=ref.get('source_epoch'),
              hardware_epoch=ref.get('hardware_epoch'),mapping_epoch=identity({'binding':'legacy_role_binding/v1','source_identity':ref.get('source_identity'),'source_epoch':ref.get('source_epoch'),'hardware_epoch':ref.get('hardware_epoch')}),transform_version='legacy_receipt/v1',temporal_kind='point',
              max_age_seconds=snapshot['temporal_policy']['max_age_seconds'][role])
            raw=dict(value=row['value'] if observed is not None else None,reason=row['reason'] if observed is not None else 'native_observation_clock_unavailable',observed_at=observed,received_at=ref['received_at'],available_at=available,
              valid_until=ref['valid_until'],source_ref=source_ref,source_id=source_id,evidence_class='native_observation')
            fields.append(normalize_observation(raw,field_spec=spec,available_at=available))
    phase=snapshot['domains'].get('energy',{}).get('charger_phase')
    if phase is not None:
        from .power_snapshot import CHARGER_MAPPING,CHARGER_STAGES
        ref=phase.get('evidence');source='ChargerStatus:validated_native_code_context'
        available=None if ref is None else ref['available_at']
        reason=phase['reason']
        if reason is None and (ref is None or ref['quality']!='derived_context' or ref['source_identity']!=source):reason='charger_context_unqualified'
        spec=dict(key='energy/charge_controller/phase/source_update_context',kind='derived_estimate',value_type='enum',unit='enum',
            enum_values=[v[1] for v in CHARGER_STAGES.values()],source_id=source,source_epoch=CHARGER_MAPPING,hardware_epoch=None,
            mapping_epoch=CHARGER_MAPPING,transform_version='charger_stage_context/v1',temporal_kind='enum_state',max_age_seconds=120)
        raw=dict(value=phase['value'] if reason is None else None,reason=reason,source_id=source,source_ref=None if ref is None else ref['digest'],
            observed_at=None if ref is None else ref['observed_at'],received_at=None if ref is None else ref['received_at'],
            valid_until=None if ref is None else ref['valid_until'],dependencies=[CHARGER_MAPPING,*([] if ref is None else [ref['digest']])])
        fields.append(normalize_observation(raw,field_spec=spec,available_at=available))
    energy=snapshot['domains'].get('energy',{});bank=energy.get('physical_bank_epoch',{});capacity=energy.get('nominal_bank_kwh',{})
    bank_context={'status':'unavailable','reason':'declared_bank_context_missing'}
    if bank.get('value') is not None and capacity.get('value') is not None and bank.get('reason') is None and capacity.get('reason') is None:
        bank_context=dict(status='declared',epoch_id=bank['value'],nominal_bank_kwh=capacity['value'],source_ref=bank['evidence']['digest'],available_at=bank['evidence']['available_at'])
    return build_household_snapshot(observations=fields,estimates=[],entity_registry={'epoch':'legacy_unmapped'},
      operating_context={'original_snapshot_id':snapshot['snapshot_id'],'bank_configuration':bank_context},as_of=snapshot['as_of'],known_at=known_at,
      temporal_policy={'groups':{}},code_revision=code_revision or snapshot['code_revision'],config_revision=snapshot['config_revision'])
