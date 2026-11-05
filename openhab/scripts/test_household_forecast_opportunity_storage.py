"""Actual durable receipt storage; synthetic inputs, explicit real-clock checks."""
from datetime import datetime,timedelta,timezone
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest
from test_household_forecast_intake import intake
from household.source_handoff_worker import capture_forecast_inputs
from household.forecast_opportunity import transition,read_head,read_for_input,HEAD
from household.codec import identity,canonical
from weather_learning.production_pv_runtime import runtime_manifest


def captured(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch);frozen,reference,_=capture_forecast_inputs(c.item,**c.args)
    arguments=dict(store=c.store,phase='captured',frozen=frozen,reference=reference,runtime_manifest=runtime_manifest(),
        clock_now=c.args['clock_now'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    return c,arguments


@pytest.mark.parametrize('count',[2,33,34])
def test_observation_checkpoint_declares_bounded_exact_state_dependencies(count):
    from household.forecast_opportunity import OBSERVATION_SCHEMA,validate,_blob
    from household.state_archive_catalog import _summary
    from household.codec import loads
    ids=[format(i+1,'064x') for i in range(count)]
    value=dict(schema=OBSERVATION_SCHEMA,phase='prepared',previous_checkpoint='a'*64,handoff_id='b'*64,
        input_retention=dict(schema='earthship-retained-forecast-inputs/v1',blob_sha256='c'*64),runtime_manifest={'source':'d'*64},
        recorded_at='2026-11-05T09:00:00+00:00',physical_state_id=ids[-1],candidate_state_id='e'*64,
        candidate_bundle_id='f'*64,numerical_original='0'*64,observation_predecessor_ids=ids,automatic_actuation=False)
    value['checkpoint_id']=identity(value)
    if count==34:
        with pytest.raises(ValueError):validate(value)
    else:
        assert validate(value)==value
        pin,raw=_blob(value);deps,_,_=_summary('weather-blobs',loads(raw),pin)
        assert all('objects/'+state_id+'.json' in deps for state_id in ids)


def test_durable_capture_is_idempotent_without_renewing_any_clock(tmp_path,monkeypatch):
    c,args=captured(tmp_path,monkeypatch);first=transition(**args);before=(c.store/HEAD).read_bytes()
    assert transition(**args)==first and (c.store/HEAD).read_bytes()==before
    read=read_for_input(c.store,c.document)
    assert read[:2]==first and read[2].content==args['frozen'].content
    assert first[1]['input_retention']==args['reference']


@pytest.mark.parametrize('refusal',['quota','guard','disk'])
def test_capture_refusal_keeps_original_inputs_without_advancing_head(tmp_path,monkeypatch,refusal):
    c,args=captured(tmp_path,monkeypatch);originals={p:p.read_bytes() for p in (c.store/'weather-blobs').iterdir()}
    if refusal=='quota':args['maximum_store_bytes']=1
    elif refusal=='guard':
        def no():raise TimeoutError('original owner deadline')
        args['guard']=no
    else:
        monkeypatch.setattr('household.forecast_opportunity.shutil.disk_usage',lambda p:SimpleNamespace(free=0))
    with pytest.raises((ValueError,TimeoutError)):transition(**args)
    assert read_head(c.store) is None and all(p.read_bytes()==raw for p,raw in originals.items())


def test_late_guard_preserves_orphan_checkpoint_and_retries_same_bytes(tmp_path,monkeypatch):
    c,args=captured(tmp_path,monkeypatch);calls=[]
    def fail():
        calls.append(True)
        if len(calls)==3:raise TimeoutError('before head swap')
    with pytest.raises(TimeoutError):transition(**(args|dict(guard=fail)))
    assert read_head(c.store) is None
    originals={p:p.read_bytes() for p in (c.store/'weather-blobs').iterdir()}
    transition(**args)
    assert all(p.read_bytes()==raw for p,raw in originals.items())


def test_real_clock_proves_checkpoint_exists_before_issue(tmp_path,monkeypatch):
    import native_solar_fixtures as native
    from weather_learning.native_forecast import make_native_component_forecast
    import household.weather_originals as custody
    now=datetime.now(timezone.utc);origin=now+timedelta(seconds=30)
    anchor=now-timedelta(hours=6)
    monkeypatch.setattr(native,'T',anchor.replace(hour=(anchor.hour//6)*6,minute=0,second=0,microsecond=0))
    forcing=make_native_component_forecast(native.snapshot(hours=72),origin=origin,available_by=now-timedelta(seconds=1),horizon_hours=24,site=native.SITE)
    c=intake(tmp_path,monkeypatch,native=forcing,source_at=now-timedelta(seconds=2))
    monkeypatch.setattr(custody,'_input_blob_signature',c.real_signature)
    current=lambda:datetime.now(timezone.utc)
    frozen,reference,_=capture_forecast_inputs(c.item,**(c.args|dict(clock_now=current)))
    pin,value=transition(store=c.store,phase='captured',frozen=frozen,reference=reference,runtime_manifest=runtime_manifest(),
        clock_now=current,guard=lambda:None,maximum_store_bytes=16*1024**2)
    assert now<=datetime.fromisoformat(value['recorded_at'])<=current()<origin
    assert max(custody._input_blob_signature(c.store/'weather-blobs'/(pin+'.json'))[-2:])<=int(origin.timestamp()*1_000_000_000)
    assert read_for_input(c.store,c.document)[:2]==(pin,value)


def test_new_checkpoint_cannot_be_backdated_into_historical_capture(tmp_path,monkeypatch):
    import household.weather_originals as custody
    c,args=captured(tmp_path,monkeypatch);synthetic=custody._input_blob_signature
    input_pin=args['reference']['blob_sha256']+'.json'
    def signature(path):return synthetic(path) if Path(path).name==input_pin else c.real_signature(path)
    monkeypatch.setattr(custody,'_input_blob_signature',signature)
    with pytest.raises(ValueError,match='born after'):transition(**args)
    assert read_head(c.store) is None


def test_phase_clock_and_original_physical_predecessor_are_monotonic(tmp_path,monkeypatch):
    c,args=captured(tmp_path,monkeypatch);transition(**args);c.now[0]=c.origin+timedelta(seconds=1)
    with pytest.raises(ValueError,match='monotonic'):
        transition(**(args|dict(phase='prepared',physical_state_id='a'*64)))
    prior=transition(**(args|dict(phase='preparing',physical_state_id='a'*64)))
    with pytest.raises(ValueError,match='physical predecessor'):
        transition(**(args|dict(phase='preparing',physical_state_id='b'*64)))
    assert read_head(c.store)==prior
    c.now[0]=c.origin+timedelta(seconds=85)
    with pytest.raises(ValueError,match='elapsed'):transition(**(args|dict(phase='preparing',physical_state_id='a'*64)))
    assert read_head(c.store)==prior


def test_damaged_head_or_missing_capture_original_refuses_recovery(tmp_path,monkeypatch):
    c,args=captured(tmp_path,monkeypatch);transition(**args);head=c.store/HEAD
    raw=head.read_bytes();head.write_bytes(raw+b' ')
    with pytest.raises(ValueError):read_for_input(c.store,c.document)
    head.write_bytes(raw);(c.store/'weather-blobs'/(args['reference']['blob_sha256']+'.json')).unlink()
    with pytest.raises(FileNotFoundError):read_for_input(c.store,c.document)
