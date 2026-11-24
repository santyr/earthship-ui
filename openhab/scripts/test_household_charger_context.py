"""Native Item-derived stage input, not physical charge acceptance calibration."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import canonical,identity
from household.power_capture import collect_charger_source
from household.power_snapshot import charger_context_row,charge_regime_context
from test_household_power_snapshot import NOW,inputs,build
from test_household_power_capture import collect


def source(*,code='773',label='Float',stamp=None,at=NOW):
    stamp=(NOW-timedelta(seconds=5)).isoformat() if stamp is None else stamp
    values={'ChargerStatus':label,'MPPT60_Native_ChargerStatusCode':code,'Schneider_ChargerStatus_LastUpdate':stamp}
    return collect_charger_source(reader=lambda item,remaining:values[item],clock=lambda:at,remaining=lambda:6.)


def packet(original=None):
    return dict(inputs(),schema='earthship-household-power-inputs/v2',charger_source=source() if original is None else original)


def reseal(value):
    value['source_sha256']=identity({k:v for k,v in value.items() if k!='source_sha256'});return value


def test_exact_stage_consumes_native_code_and_preserves_original_expiry():
    a=source();b=source(at=NOW+timedelta(seconds=1))
    ra=charger_context_row(a,as_of=NOW);rb=charger_context_row(b,as_of=NOW+timedelta(seconds=1))
    assert ra['value']==rb['value']=='float'
    assert ra['evidence']['valid_until']==rb['evidence']['valid_until']==(NOW+timedelta(seconds=115)).isoformat()
    assert ra['evidence']['observed_at']==NOW.isoformat() and rb['evidence']['observed_at']!=(ra['evidence']['observed_at'])
    assert ra['basis']=='derived_stage_context_not_device_measurement' and ra['evidence']['hardware_epoch'] is None


@pytest.mark.parametrize('code,label,phase,regime',[
    ('768','Not Charging','not_charging','currently_inactive'),('769','Bulk','bulk','bulk_acceptance_unqualified'),
    ('770','Absorption','absorption','regulated_acceptance_unqualified'),('773','Float','float','regulated_acceptance_unqualified'),
    ('774','No Float','no_float','no_float_acceptance_unqualified'),('771','Overcharge','overcharge','protection_or_equalization'),
    ('772','Equalize','equalize','protection_or_equalization'),('776','Charger Disabled','disabled','currently_inactive')])
def test_stage_regimes_remain_distinct_without_inventing_completion_or_capacity(code,label,phase,regime):
    row=charger_context_row(source(code=code,label=label),as_of=NOW)
    result=charge_regime_context({'charger_phase':row},as_of=NOW,now=NOW)
    assert result['phase']==phase and result['acceptance_regime']==regime
    assert result['completion']=='unknown' and result['completion_eta_minutes'] is None
    assert result['acceptance_model_qualified'] is False and result['recoverable_capacity_inference']=='not_supported'


@pytest.mark.parametrize('damage',['stale','future','label','unknown','fractional','changed','source_hash','mapping','clock','shape'])
def test_missing_unqualified_or_changing_stage_is_not_fresh_float(damage):
    original=source()
    if damage=='stale':original=source(stamp=(NOW-timedelta(seconds=121)).isoformat())
    elif damage=='future':original=source(stamp=(NOW+timedelta(seconds=1)).isoformat())
    elif damage=='label':original=source(label='Bulk')
    elif damage=='unknown':original=source(code='999')
    elif damage=='fractional':original=source(code='773.0')
    elif damage=='changed':original['rows'][-1]['raw']=(NOW-timedelta(seconds=1)).isoformat();reseal(original)
    elif damage=='source_hash':original['source_sha256']='f'*64
    elif damage=='mapping':original['mapping_sha256']='f'*64;reseal(original)
    elif damage=='clock':original['available_at']=(NOW+timedelta(seconds=1)).isoformat();reseal(original)
    else:original['credential']='forbidden';reseal(original)
    if damage in ('source_hash','mapping','clock','shape'):
        with pytest.raises(ValueError):charger_context_row(original,as_of=NOW)
    else:assert charger_context_row(original,as_of=NOW)['value'] is None


def test_common_collector_version_and_local_optional_failure_preserve_power():
    values={'ChargerStatus':'Float','MPPT60_Native_ChargerStatusCode':'773','Schneider_ChargerStatus_LastUpdate':NOW.isoformat()}
    value=collect(charger_reader=lambda item,remaining:values[item])
    assert value['schema']=='earthship-household-power-inputs/v2'
    result=build(value);energy=result['snapshot']['domains']['energy']
    assert energy['charger_phase']['value']=='float' and energy['battery_power_w']['value']==-500
    def missing(*args,**kwargs):raise OSError('optional stage unavailable')
    value=collect(charger_reader=missing)
    energy=build(value)['snapshot']['domains']['energy']
    assert energy['charger_phase']['value'] is None and energy['battery_power_w']['value']==-500
    assert collect()['schema']=='earthship-household-power-inputs/v1'


def test_collection_uses_existing_total_deadline():
    ticks=[0.]
    def slow(item,remaining):ticks[0]=16.;return 'Float'
    with pytest.raises(ValueError,match='deadline'):collect(charger_reader=slow,monotonic=lambda:ticks[0])


def test_versioned_context_replays_and_enters_history_as_derived_not_physical(tmp_path):
    from household.state_sources import snapshot_from_legacy
    from household.action_history import record_snapshot_facts
    from household.state_history import HistoryStore
    from household.power_snapshot import replay_power_snapshot
    receipt=build(packet())
    assert replay_power_snapshot(receipt,runtime_manifest=receipt['runtime_manifest'])==receipt
    shared=snapshot_from_legacy(receipt['snapshot'],known_at=receipt['snapshot']['as_of']).to_dict()
    f=shared['fields']['energy/charge_controller/phase/source_update_context']
    assert f['value']=='float' and f['kind']=='derived_estimate'
    assert f['transform_version']=='charger_stage_context/v1'
    store=HistoryStore(tmp_path/'history')
    record_snapshot_facts(shared,store=store,available_at=NOW.isoformat(),guard=lambda:None)
    facts=store.read_as_known(keys=[f['key']],as_of=NOW.isoformat(),known_at=NOW.isoformat(),policy={})
    assert len(facts)==1 and facts[0]['kind']=='derived_estimate'


def test_stage_expiry_is_local_and_replay_cannot_change_the_original_stage():
    from household.power_snapshot import replay_power_snapshot
    receipt=build(packet());value=deepcopy(receipt)
    value['snapshot']['domains']['energy']['charger_phase']['value']='bulk'
    value['receipt_sha256']=identity({k:v for k,v in value.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError):replay_power_snapshot(value,runtime_manifest=value['runtime_manifest'])
    row=receipt['snapshot']['domains']['energy']['charger_phase']
    result=charge_regime_context({'charger_phase':row},as_of=NOW,now=NOW+timedelta(seconds=115))
    assert result['phase'] is None and result['completion']=='unknown'



def test_existing_terminal_power_enters_typed_history_without_capacity_epoch_inference(tmp_path):
    from household.state_sources import snapshot_from_legacy
    from household.action_history import record_snapshot_facts
    from household.state_history import HistoryStore
    receipt=build(packet());original=receipt['snapshot']['domains']['energy']['battery_power_w']
    snapshot=snapshot_from_legacy(receipt['snapshot'],known_at=NOW.isoformat()).to_dict()
    field=snapshot['fields']['energy/battery_bank/dc_power/terminal']
    assert field['value']==-500 and field['unit']=='W' and field['kind']=='measurement'
    assert field['source_ref']==original['evidence']['digest']
    assert field['observed_at']==original['evidence']['observed_at']
    assert field['valid_until']==original['evidence']['valid_until']
    assert field['hardware_epoch'] is None
    store=HistoryStore(tmp_path/'history')
    result=record_snapshot_facts(snapshot,store=store,available_at=NOW.isoformat(),guard=lambda:None)
    assert result['fact_ids']
    facts=store.read_as_known(keys=[field['key']],as_of=NOW.isoformat(),known_at=NOW.isoformat(),policy={})
    assert len(facts)==1 and facts[0]['value']==-500 and facts[0]['kind']=='measurement'
    assert facts[0]['event_at']==field['observed_at'] and facts[0]['source_ref']==field['source_ref']
