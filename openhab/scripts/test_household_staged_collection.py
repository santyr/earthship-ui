"""Earlier temperature and later power cutoffs over synthetic source fixtures."""
from datetime import timedelta
from pathlib import Path
import pytest

from test_household_shared_thermal_collection import backend_fixture
from test_household_cycle_sources import collector_fixture
from household.source_handoff_worker import collect_common_thermal,collect_common_sources
from household.thermal_inputs import RetainedThermalCollection
from household.codec import loads
from household.power_snapshot import replay_power_snapshot


def test_later_power_uses_original_temperature_cutoff_without_renewing_query_budget(tmp_path,monkeypatch):
    late=tmp_path/'late';late.mkdir()
    collector,_,_,_,now=collector_fixture(late,monkeypatch)
    early=tmp_path/'early';early.mkdir()
    at=now-timedelta(seconds=20)
    from thermal_model.temperature_history import STREAMS
    epochs={role:collector.phases[stream] for role,(stream,_,_) in STREAMS.items()}
    adapter,backend,requests,_=backend_fixture(early,monkeypatch,at=at,epochs=epochs)
    retained=collect_common_thermal(native_backend=backend,issue=adapter.issue,known_at=at,
        remaining=lambda:6.,guard=lambda:None)
    expired=backend.budget.clock()-1;backend.budget.deadline=expired
    def duplicate(**kw):pytest.fail('later power phase queried native temperatures again')
    collector.native=duplicate
    originals,inputs=collect_common_sources(collector=collector,issue=adapter.issue,retained_thermal=retained,
        remaining=lambda:6.,guard=lambda:None)
    assert backend.calls==1 and backend.budget.deadline==expired
    receipt=originals['power_receipt'];base=receipt['inputs']['bundle']['base_inputs']
    assert base['as_of']==now.isoformat()
    packets=[loads(row['raw']) for row in base['sources'] if row['kind']=='native_temperature']
    assert len(packets)==3 and all(p['targets']==[at.isoformat()] and p['assessed_at']==at.isoformat() for p in packets)
    assert receipt['snapshot']['domains']['energy']['inverter_output_w']['value']==1000
    assert receipt['snapshot']['domains']['thermal']['mass_temperature']['value']==65
    assert inputs['current']['mass']['value']==99
    assert replay_power_snapshot(receipt,runtime_manifest=receipt['runtime_manifest'])==receipt


@pytest.mark.parametrize('damage',['query','config','epoch','future','too_old','issue'])
def test_later_source_changes_and_invalid_cutoffs_refuse_without_query_retry(tmp_path,monkeypatch,damage):
    adapter,backend,requests,path=backend_fixture(tmp_path,monkeypatch)
    retained=collect_common_thermal(native_backend=backend,issue=adapter.issue,known_at=requests['air']['assessed_at'],
        remaining=lambda:6.,guard=lambda:None)
    backend.budget.deadline=backend.budget.clock()-1
    if damage=='query':path.write_bytes(path.read_bytes()+b' ')
    elif damage=='config':Path(backend.settings['native_policy']).write_bytes(b'changed original')
    elif damage=='epoch':requests['air']['sensor_epoch']='13111111-1111-4111-8111-111111111111'
    elif damage in ('future','too_old'):
        from household.capture import collect_inputs
        at=retained.cutoff
        policy=dict(requirements={'thermal':['air_temperature']},max_age_seconds={'air_temperature':120},max_skew_seconds=60)
        with pytest.raises(ValueError):
            collect_inputs(epochs={'air_temperature':backend.epochs['air']},policy=policy,
                receipt_reader=lambda *a:None,native_reader=retained,native_cutoff=at,
                clock=lambda:at+timedelta(seconds=-1 if damage=='future' else 61))
        assert backend.calls==1;return
    else:
        def collector(**kw):pytest.fail('wrong issue invoked the late collector')
        with pytest.raises(ValueError):
            collect_common_sources(collector=collector,issue=adapter.issue+timedelta(minutes=5),retained_thermal=retained,
                remaining=lambda:6.,guard=lambda:None)
        assert backend.calls==1;return
    with pytest.raises((ValueError,OSError)):retained(**requests['air'])
    assert backend.calls==1


def test_detached_acquisition_cannot_be_caller_constructed():
    with pytest.raises(TypeError):RetainedThermalCollection()


def test_final_callback_cannot_change_an_already_checked_configuration(tmp_path,monkeypatch):
    adapter,backend,requests,_=backend_fixture(tmp_path,monkeypatch)
    retained=collect_common_thermal(native_backend=backend,issue=adapter.issue,known_at=requests['air']['assessed_at'],
        remaining=lambda:6.,guard=lambda:None)
    calls=[]
    def guard():
        calls.append(1)
        if len(calls)==7:Path(retained.bindings[0][0]).write_bytes(b'mutated after read')
    with pytest.raises(ValueError):retained.verify(guard=guard)
    assert len(calls)==7


def test_later_snapshot_withholds_expired_temperature_instead_of_renewing_it(tmp_path,monkeypatch):
    late=tmp_path/'late';late.mkdir()
    collector,_,_,_,now=collector_fixture(late,monkeypatch)
    early=tmp_path/'early';early.mkdir()
    from thermal_model.temperature_history import STREAMS
    epochs={role:collector.phases[stream] for role,(stream,_,_) in STREAMS.items()}
    at=now-timedelta(seconds=20)
    adapter,backend,requests,_=backend_fixture(early,monkeypatch,at=at,epochs=epochs,received=at-timedelta(seconds=110))
    retained=collect_common_thermal(native_backend=backend,issue=adapter.issue,known_at=at,
        remaining=lambda:6.,guard=lambda:None)
    result,_=collect_common_sources(collector=collector,issue=adapter.issue,retained_thermal=retained,
        remaining=lambda:6.,guard=lambda:None)
    snapshot=result['power_receipt']['snapshot']
    mass=snapshot['domains']['thermal']['mass_temperature']
    assert mass['value'] is None and mass['reason']=='expired_source'
    assert mass['evidence']['valid_until']==(at+timedelta(seconds=10)).isoformat()
    assert snapshot['domains']['energy']['inverter_output_w']['value']==1000
    assert backend.calls==1
