from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
from hashlib import sha256
import pytest
from household.codec import canonical, identity
from household.observation_update import (prepare_observation_update, replay_observation_update,
    PreparedObservationUpdate, MAX_BYTES)
from test_household_power_snapshot import build, inputs, RUNTIME
from test_household_energy_configuration import prepare as configuration
from local_measurement_test_support import NOW


def configuration_at(at=NOW):
    return configuration(bank_available_at=at-timedelta(seconds=2),
        topology_available_at=at-timedelta(seconds=1),as_of=at,created_at=at)


def prepare(**changes):
    return prepare_observation_update(**{**dict(power_receipt=build(),energy_configuration=configuration_at(),
        runtime_manifest=RUNTIME,producer_revision='c'*40,expected_previous_state_id='a'*64,
        prepared_at=(NOW+timedelta(seconds=2)).isoformat()),**changes})


def reseal(value):
    value['update_id']=identity({k:v for k,v in value.items() if k!='update_id'})
    return canonical(value)


def test_observation_preparation_requires_no_forecast_issue_or_handoff():
    update=prepare();value=update.to_dict();snapshot=update.snapshot().to_dict()
    assert snapshot['as_of']==snapshot['known_at']==(NOW+timedelta(seconds=2)).isoformat()
    assert snapshot['fields']['energy/battery_bank/dc_power/terminal']['value']==-500
    assert snapshot['operating_context']['bank_configuration']['nominal_bank_kwh']==20.48
    assert snapshot['operating_context']['original_snapshot_id']==value['power_receipt']['snapshot']['snapshot_id']
    assert value['automatic_actuation'] is False
    assert all(name not in value for name in ('forecast','handoff','issue','advisories'))


def test_preparation_keeps_source_clocks_and_expiry_exact():
    original=build();update=prepare(power_receipt=original)
    field=update.snapshot().to_dict()['fields']['energy/battery_bank/dc_power/terminal']
    old=original['snapshot']['domains']['energy']['battery_power_w']['evidence']
    for key in ('observed_at','received_at','available_at','valid_until','source_epoch'):
        assert field[key]==old[key]
    assert field['source_ref']==old['digest']


def test_old_sources_are_unavailable_without_extending_validity():
    update=prepare(prepared_at=(NOW+timedelta(minutes=5)).isoformat())
    field=update.snapshot().to_dict()['fields']['energy/battery_bank/dc_power/terminal']
    assert field['value'] is None and field['reason']=='expired_source'
    assert field['valid_until']==(NOW+timedelta(seconds=115)).isoformat()


def test_missing_one_native_field_preserves_other_domains():
    source=inputs();row=source['power_sources'][0];raw=json.loads(row['raw'])
    raw['fields']['pv.input_power_w']=dict(status='unavailable',reason='input_unavailable',
        observedAt=None,validUntil=None,watts=None)
    row['raw']=json.dumps(raw);row['expected_sha256']=sha256(row['raw'].encode()).hexdigest()
    fields=prepare(power_receipt=build(source)).snapshot().to_dict()['fields']
    assert fields['energy/charge_controller/dc_input_power/input_terminal']['value'] is None
    assert fields['energy/charge_controller/dc_output_power/output_terminal']['value']==1900
    assert fields['energy/battery_bank/reported_soc/bms_aggregate']['value'] is not None


def test_incomplete_source_retention_is_opt_in_and_does_not_change_legacy_output():
    from household.state_sources import snapshot_from_legacy
    source=inputs();row=source['power_sources'][0];raw=json.loads(row['raw'])
    raw['fields']['pv.input_power_w']=dict(status='unavailable',reason='input_unavailable',
        observedAt=None,validUntil=None,watts=None)
    row['raw']=json.dumps(raw);row['expected_sha256']=sha256(row['raw'].encode()).hexdigest()
    receipt=build(source);args=dict(known_at=NOW.isoformat(),include_unavailable=True,source_only=True)
    original=snapshot_from_legacy(receipt['snapshot'],**args).to_dict()
    explicit=snapshot_from_legacy(receipt['snapshot'],retain_incomplete_sources=False,**args).to_dict()
    retained=snapshot_from_legacy(receipt['snapshot'],retain_incomplete_sources=True,**args).to_dict()
    key='energy/charge_controller/dc_input_power/input_terminal'
    assert original==explicit and key not in original['fields']
    assert retained['fields'][key]['reason']=='field_unavailable'
    assert retained['fields'][key]['observed_at'] is None
    assert retained['fields'][key]['source_ref']==row['expected_sha256']
    assert all(retained['fields'][k]==v for k,v in original['fields'].items())
    with pytest.raises(ValueError):snapshot_from_legacy(receipt['snapshot'],known_at=NOW.isoformat(),retain_incomplete_sources=True)


def test_native_bms_unavailability_retains_original_without_a_physical_clock():
    source=inputs();row=source['base_inputs']['sources'][0];raw=json.loads(row['raw'])
    raw.update(status='unavailable',reason='input_stale',observedAt=None,scaleObservedAt=None,validUntil=None,soc=None)
    row['raw']=json.dumps(raw);row['expected_sha256']=sha256(row['raw'].encode()).hexdigest()
    field=prepare(power_receipt=build(source)).snapshot().to_dict()['fields']['energy/battery_bank/reported_soc/bms_aggregate']
    assert field['status']=='unavailable' and field['value'] is None
    assert field['observed_at'] is None and field['valid_until'] is None
    assert field['source_ref']==row['expected_sha256']


def test_capsule_and_returned_snapshot_are_detached_from_inputs():
    receipt=build();before=deepcopy(receipt);update=prepare(power_receipt=receipt);content=update.content
    assert receipt==before
    receipt['snapshot']['domains']['energy']['battery_power_w']['value']=99
    update.to_dict()['snapshot']['fields'].clear()
    update.snapshot().to_dict()['fields'].clear()
    assert update.content==content and update.snapshot().to_dict()['fields']


@pytest.mark.parametrize('damage',['runtime','predecessor'])
def test_replay_requires_original_runtime_and_predecessor(damage):
    update=prepare()
    with pytest.raises(ValueError,match='runtime or preceding state'):
        replay_observation_update(update,runtime_manifest={'fixture.py':'e'*64} if damage=='runtime' else RUNTIME,
            expected_previous_state_id='b'*64 if damage=='predecessor' else 'a'*64)


@pytest.mark.parametrize('damage',['field','clock','configuration','raw','authority','extra'])
def test_resealed_capsule_cannot_change_derived_fields_or_originals(damage):
    value=prepare().to_dict()
    if damage=='field':value['snapshot']['fields']['energy/battery_bank/dc_power/terminal']['value']=1
    elif damage=='clock':value['prepared_at']=(NOW-timedelta(seconds=1)).isoformat()
    elif damage=='configuration':value['energy_configuration']['bank_source']['raw']='{}'
    elif damage=='raw':value['power_receipt']['inputs']['bundle']['power_sources'][0]['raw']='{}'
    elif damage=='authority':value['automatic_actuation']=True
    else:value['forecast']={}
    with pytest.raises(ValueError):PreparedObservationUpdate(reseal(value))


def test_preparation_refuses_a_future_original_configuration():
    with pytest.raises(ValueError,match='configuration unavailable'):
        prepare(energy_configuration=configuration_at(NOW+timedelta(seconds=10)))


@pytest.mark.parametrize('argument,value',[
    ('producer_revision','not-a-revision'),('expected_previous_state_id','not-an-id'),
    ('runtime_manifest',{'other.py':'d'*64}),('energy_configuration',{}),
])
def test_explicit_original_context_is_required(argument,value):
    with pytest.raises(ValueError):prepare(**{argument:value})


def test_replay_and_preparation_do_not_acquire_inputs_or_run_models(monkeypatch):
    import household.forecast_graph as graph
    import household.advisories as advice
    receipt=build();config=configuration_at()
    def forbidden(*args,**kwargs):pytest.fail('I/O or numerical evaluation during observation preparation')
    monkeypatch.setattr(Path,'read_bytes',forbidden)
    monkeypatch.setattr('builtins.open',forbidden)
    monkeypatch.setattr(graph,'evaluate_forecast_products',forbidden)
    monkeypatch.setattr(advice,'coordinate_advice',forbidden)
    update=prepare(power_receipt=receipt,energy_configuration=config)
    assert replay_observation_update(update,runtime_manifest=RUNTIME,expected_previous_state_id='a'*64).content==update.content


def test_observation_capsule_is_bounded_and_canonical():
    with pytest.raises(ValueError):PreparedObservationUpdate(b' '*(MAX_BYTES+1))
    with pytest.raises(ValueError):PreparedObservationUpdate(prepare().content+b'\n')


def test_observation_assembly_preserves_exact_as_issued_forecast():
    from test_household_state_openhab_views import forecast_state
    from household.state_fields import clock
    from household.state_publication import assemble_household_state
    previous=forecast_state();at=clock(previous['published_at'])+timedelta(minutes=1)
    source=inputs();source['base_inputs']['as_of']=source['base_inputs']['created_at']=at.isoformat()
    for row in source['base_inputs']['sources']+source['power_sources']:
        raw=json.loads(row['raw']);delta=int((at-NOW).total_seconds()*1000)
        def shifted(value):
            if isinstance(value,dict):return {key:shifted(item) for key,item in value.items()}
            if type(value) is int and value>10**12:return value+delta
            return value
        row['raw']=json.dumps(shifted(raw));row['expected_sha256']=sha256(row['raw'].encode()).hexdigest()
        row['persisted_at']=at.isoformat()
    update=prepare(power_receipt=build(source),energy_configuration=configuration_at(at),
        expected_previous_state_id=previous['state_id'],prepared_at=(at+timedelta(seconds=2)).isoformat())
    original=deepcopy(previous)
    state=assemble_household_state(snapshot=update.snapshot(),forecast=previous['forecast'],advisories=None,
        history={},applicability={},previous_state=previous,now=update.to_dict()['prepared_at'])
    assert state['forecast']==original['forecast'] and previous==original
    assert state['applicability']['same_snapshot'] is False
    assert state['applicability']['forecast_input_snapshot_id']==previous['forecast']['input_snapshot_id']
    assert state['snapshot']['snapshot_id']!=previous['snapshot']['snapshot_id']
    assert state['previous_state_id']==previous['state_id']
