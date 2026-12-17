"""Energy source interpretation does not require a thermal prediction."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import canonical,identity
from household.energy_source_snapshot import bind_independent_energy_snapshot,restore_independent_energy_snapshot
from household_calibrated_energy import storage_inputs
from household.power_flows import project_power_flows
from household.power_snapshot import compile_power_inputs
from test_household_model_snapshot import source_at
from test_household_energy_configuration import prepare,AT
from test_household_energy_persistence import metric,fixture as legacy_fixture
from test_household_power_flows import declaration


def source():
    original=source_at(AT);inputs=deepcopy(original['inputs'])
    inputs['bundle']['base_inputs']['sources'][0]['source_identity']='BMS_SOC_Evidence_JSON'
    return compile_power_inputs(**inputs,runtime_manifest=original['runtime_manifest'])


def snapshot(**changes):
    issue=AT+timedelta(seconds=15)
    return bind_independent_energy_snapshot(**(dict(source_receipt=source(),energy_configuration=prepare(),
        issue=issue.isoformat(),created_at=(issue+timedelta(seconds=1)).isoformat(),code_revision='e'*40)|changes))


def test_energy_configuration_and_storage_initials_need_no_thermal_or_decoder(monkeypatch):
    receipt=source();configuration=prepare()
    import household.weather_snapshot as weather
    import household.power_snapshot as power
    def forbidden(*args,**kwargs):pytest.fail('thermal preparation or implicit source decoder execution')
    monkeypatch.setattr(weather,'bind_weather_snapshot',forbidden)
    monkeypatch.setattr(power,'replay_power_snapshot',forbidden)
    snap=snapshot(source_receipt=receipt,energy_configuration=configuration)
    doc=snap.to_dict();issue=AT+timedelta(seconds=15)
    assert doc['schema']=='earthship-household-snapshot/v8' and doc['as_of']==issue.isoformat()
    assert doc['created_at']==(issue+timedelta(seconds=1)).isoformat()
    assert 'weather_context_sha256' not in doc
    assert doc['original_power_snapshot_id']==receipt['snapshot']['snapshot_id']
    assert doc['source_receipt_sha256']==receipt['receipt_sha256']
    initial=storage_inputs(snap,topology_source=declaration(issue),origin=issue)
    assert initial['reason'] is None and initial['current_load_reason'] is None
    assert initial['current_load_w']==1000 and initial['nominal_bank_kwh']==20.48
    assert restore_independent_energy_snapshot(doc,snap.source_context).to_dict()==doc
    assert source()==receipt and configuration.to_dict()==prepare().to_dict()


def test_energy_roles_match_the_original_thermal_bound_path(tmp_path,monkeypatch):
    old,metric_source,now=legacy_fixture(tmp_path,monkeypatch)
    from household.control_contracts import instant
    origin=instant(old.to_dict()['as_of'])
    new=bind_independent_energy_snapshot(source_receipt=old.source_receipt,energy_configuration=old.energy_configuration,
        issue=origin.isoformat(),created_at=old.to_dict()['created_at'],code_revision=old.to_dict()['code_revision'])
    assert new.to_dict()['domains']['energy']==old.to_dict()['domains']['energy']
    assert storage_inputs(new,topology_source=declaration(origin),origin=origin)==storage_inputs(old,topology_source=declaration(origin),origin=origin)
    left=project_power_flows(snapshot=new,topology_source=declaration(origin),now=now,metric_source=metric_source)
    right=project_power_flows(snapshot=old,topology_source=declaration(origin),now=now,metric_source=metric_source)
    assert {k:v for k,v in left.items() if k not in ('snapshot_id','projection_sha256')}=={k:v for k,v in right.items() if k not in ('snapshot_id','projection_sha256')}


@pytest.mark.parametrize('damage',['source_after_issue','configuration_after_issue','constructed_before_issue','receipt_identity','snapshot_identity'])
def test_original_clock_and_receipt_boundaries_are_not_relaxed(damage):
    receipt=source();configuration=prepare();issue=AT+timedelta(seconds=15);created=issue+timedelta(seconds=1)
    if damage=='source_after_issue':issue=AT-timedelta(seconds=1)
    elif damage=='configuration_after_issue':configuration=prepare(as_of=AT+timedelta(seconds=20),created_at=AT+timedelta(seconds=20))
    elif damage=='constructed_before_issue':created=issue-timedelta(seconds=1)
    elif damage=='receipt_identity':receipt['receipt_sha256']='f'*64
    else:
        receipt['snapshot']['domains']['energy']['battery_soc']['value']=9
        receipt['receipt_sha256']=identity({k:v for k,v in receipt.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError):snapshot(source_receipt=receipt,energy_configuration=configuration,issue=issue.isoformat(),created_at=created.isoformat())


def test_expired_load_does_not_erase_other_available_energy_fields():
    issue=AT+timedelta(seconds=31)
    snap=snapshot(issue=issue.isoformat(),created_at=(issue+timedelta(seconds=1)).isoformat())
    rows=snap.to_dict()['domains']['energy']
    assert rows['estimated_load_w']['value'] is None and rows['estimated_load_w']['reason']=='expired_source'
    assert rows['battery_power_w']['value']==-500
    assert rows['nominal_bank_kwh']['value']==20.48
    initial=storage_inputs(snap,topology_source=declaration(issue),origin=issue)
    assert initial['reason'] is None and initial['current_load_reason']=='required_source_unavailable'


def test_reidentified_interpretation_cannot_change_original_configured_load():
    snap=snapshot();document=snap.to_dict()
    document['domains']['energy']['estimated_load_w']['value']=2
    document['snapshot_id']=identity({k:v for k,v in document.items() if k!='snapshot_id'})
    with pytest.raises(ValueError):restore_independent_energy_snapshot(document,snap.source_context)
