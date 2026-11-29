"""Synthetic raw-query/budget fixtures; no live capture or model qualification."""
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace

import pytest

from household.thermal_inputs import shared_temperature_points,SharedThermalCollection
from household.codec import canonical
from openhab_runtime_io import ReadBudget
from thermal_model.temperature_history import STREAMS,POLICY
from weather_temperature_evidence import TemperaturePolicy
from weather_temperature_sources import replay_temperature_source
import weather_temperature_source_segments as codec
import test_weather_temperature_source_segments as fixture


@pytest.mark.parametrize('borrowed',[False,True])
def test_original_publication_scope_reuses_decode_but_reads_every_original(tmp_path,borrowed):
    import sys
    from contextlib import nullcontext
    import weather_temperature_segmented_binding as binding
    from household_cycle import publication_temperature_reads
    source=codec.build_shared_temperature_source(**fixture.request([(fixture.AT,fixture.envelope(fixture.AT))]))
    path,source=fixture.retain(codec,tmp_path/'reuse',source)
    def control():pass
    labels={codec.replay_shared_temperature_source.__code__:'decode',codec._read_checked.__code__:'read',control.__code__:'control'}
    counts=dict(decode=0,read=0,control=0);tool=4
    def event(code,offset):counts[labels[code]]+=1
    original=binding._source_operation
    sys.monitoring.use_tool_id(tool,'original-native-collection-reuse')
    try:
        sys.monitoring.register_callback(tool,sys.monitoring.events.PY_START,event)
        for code in labels:sys.monitoring.set_local_events(tool,code,sys.monitoring.events.PY_START)
        control()
        with publication_temperature_reads(lambda:6.):
            active=[True]
            def early():
                if not active[0]:raise ValueError('original early query lease expired')
                return 3.
            with publication_temperature_reads(early,reuse_job=True) if borrowed else nullcontext():
                retained=binding.read_shared_temperature_source(path.parent,path,guard=early)
            active[0]=False
            first=counts['read']
            expected=binding.replay_shared_temperature_source(retained,guard=lambda:6.)
            assert binding.replay_shared_temperature_source(retained,guard=lambda:6.)==expected
            assert counts['decode']==1 and counts['read']>first and counts['control']==1
            packet=shared_temperature_points(retained,guard=lambda:6.)
            assert counts['decode']==1
            assert set(packet)=={'air','mass','outdoor'}
            path.write_bytes(path.read_bytes()+b' ')
            with pytest.raises(ValueError):binding.replay_shared_temperature_source(retained,guard=lambda:6.)
        assert binding._source_operation is original
    finally:
        for code in labels:sys.monitoring.set_local_events(tool,code,0)
        sys.monitoring.register_callback(tool,sys.monitoring.events.PY_START,None);sys.monitoring.free_tool_id(tool)


@pytest.mark.parametrize('option',[1,None,'yes'])
def test_borrowed_temperature_scope_requires_explicit_boolean(option):
    import weather_temperature_segmented_binding as binding
    from household_cycle import publication_temperature_reads
    original=binding._source_operation
    with pytest.raises(ValueError):
        with publication_temperature_reads(lambda:6.,reuse_job=option):pytest.fail('invalid scope entered')
    assert binding._source_operation is original


@pytest.mark.parametrize('barrier',[None,'null','invalid','epoch'])
@pytest.mark.parametrize('segmented',[False,True])
def test_point_projection_preserves_original_raw_selection_and_barriers(tmp_path,monkeypatch,barrier,segmented):
    if segmented:monkeypatch.setattr(codec,'MAX_SEGMENT_BYTES',5000)
    end=fixture.AT+timedelta(hours=24)
    rows=[(fixture.AT,fixture.envelope(fixture.AT)),
          (end-timedelta(seconds=150),fixture.envelope(end-timedelta(seconds=150))),
          (end-timedelta(seconds=90),fixture.envelope(end-timedelta(seconds=90)))]
    if barrier:
        at=end-timedelta(seconds=30)
        raw=None if barrier=='null' else ('invalid' if barrier=='invalid' else fixture.envelope(at,session=fixture.RESET))
        rows.append((at,raw))
    args=fixture.request(rows,targets=[fixture.AT,end])
    source=codec.build_shared_temperature_source(**args)
    _,source=fixture.retain(codec,tmp_path/'raw',source)
    points=shared_temperature_points(source,guard=lambda:None)
    original=fixture.oracle(args)
    for role,packet in points.items():
        assert canonical(replay_temperature_source(packet))==canonical([original[role][-1]])
        assert packet['native_rows'][0][0]==(end-timedelta(seconds=150)).isoformat()
        assert packet['native_rows'][0][1]==rows[1][1]
        assert len(packet['native_rows'])==len(rows)-1
        assert packet['release_authority'] is False


def backend_fixture(tmp_path,monkeypatch,*,at=None,epochs=None,received=None,missing_role=None):
    epochs=fixture.EPOCHS if epochs is None else epochs
    contexts={role:dict(stream=stream,policy=TemperaturePolicy(model,sensor,**POLICY),
        sensor_epoch=epochs[role]) for role,(stream,model,sensor) in STREAMS.items()}
    monkeypatch.setattr(fixture,'contexts',lambda:contexts)
    at=fixture.AT if at is None else at
    def measured(document):
        for record in document['records'].values():record['temperatureF']=65
        if missing_role is not None:
            del document['records'][contexts[missing_role]['stream']]
    source=codec.build_shared_temperature_source(rows=[(at,fixture.envelope(at,damage=measured,received=received))],
        targets=[at],assessed_at=at,contexts=contexts)
    source_path,_=fixture.retain(codec,tmp_path/'raw',source)
    backend=SimpleNamespace(budget=ReadBudget(85,max_requests=24,min_request_interval=1),
        source_profile='segmented-v1',calls=0,checks=0,settings={},hashes={},epochs=epochs)
    from hashlib import sha256
    for name in ('release_inputs_path','token_file','journal_dsn_file','native_db_config','native_policy'):
        path=tmp_path/(name+'.json');raw=('synthetic config '+name).encode();path.write_bytes(raw);path.chmod(0o600)
        backend.settings[name]=str(path);backend.hashes[name]=sha256(raw).hexdigest()
    def collect(**request):
        backend.calls+=1;backend.budget.remaining()
        assert request==dict(issue=at+timedelta(seconds=30),known_at=at)
        return dict(native_source_paths={role:str(source_path) for role in STREAMS},current={'mass':{'value':99}},
            forecast={'origin':(at+timedelta(seconds=30)).isoformat()})
    def verify():backend.checks+=1;backend.budget.remaining()
    backend.collect=collect;backend.verify_unchanged=verify
    adapter=SharedThermalCollection(backend,issue=at+timedelta(seconds=30))
    requests={role:dict(**context,targets=[at],assessed_at=at,remaining_timeout=lambda:6.)
        for role,context in contexts.items()}
    return adapter,backend,requests,source_path


def test_three_physical_roles_reuse_one_collection_and_keep_measured_mass(tmp_path,monkeypatch):
    adapter,backend,requests,_=backend_fixture(tmp_path,monkeypatch)
    original=backend.budget.deadline
    packets={role:adapter(**request) for role,request in requests.items()}
    assert backend.calls==1 and backend.budget.deadline<original
    assert backend.budget.remaining()<=6 and backend.budget.max_requests==24
    measured=replay_temperature_source(packets['mass'])[0][1]['temperatureF']
    assert measured!=99 and adapter.inputs()['current']['mass']['value']==99
    changed=adapter.inputs();changed['current']['mass']['value']=0
    assert adapter.inputs()['current']['mass']['value']==99


@pytest.mark.parametrize('damage',['deadline','cutoff','epoch','child'])
def test_changed_or_expired_collection_is_refused_without_another_query(tmp_path,monkeypatch,damage):
    adapter,backend,requests,path=backend_fixture(tmp_path,monkeypatch)
    adapter(**requests['air'])
    request=deepcopy(requests['mass'])
    if damage=='deadline':request['remaining_timeout']=lambda:0.
    elif damage=='cutoff':
        request['assessed_at']+=timedelta(seconds=1);request['targets']=[request['assessed_at']]
    elif damage=='epoch':request['sensor_epoch']=fixture.RESET
    else:
        # The real native backend guards these retained files on every access.
        original_verify=backend.verify_unchanged
        def verify():
            original_verify();codec.read_shared_temperature_source(path.parent,path)
        backend.verify_unchanged=verify
        manifest=codec._parse_manifest(path.read_bytes())
        (path.parent/manifest['segments'][0]['name']).unlink()
    with pytest.raises((ValueError,OSError)):adapter(**request)
    assert backend.calls==1


def test_started_collection_failure_is_not_retried(tmp_path,monkeypatch):
    adapter,backend,requests,_=backend_fixture(tmp_path,monkeypatch)
    def fail(**kw):backend.calls+=1;raise ValueError('synthetic source interruption')
    backend.collect=fail
    with pytest.raises(ValueError):adapter(**requests['air'])
    with pytest.raises(ValueError):adapter(**requests['mass'])
    assert backend.calls==1


def test_common_collector_uses_supplied_history_without_native_database_queries(tmp_path,monkeypatch):
    from test_household_cycle_sources import collector_fixture
    from weather_temperature_sources import build_temperature_source
    collector,_,_,connections,now=collector_fixture(tmp_path,monkeypatch)
    calls=[]
    def point(**request):
        timeout=request.pop('remaining_timeout')
        assert 0<timeout()<=6
        calls.append(request)
        return build_temperature_source(rows=[],**request)
    def duplicate(**kw):pytest.fail('common collection opened a second native history query')
    collector.native=duplicate
    result=collector(issue=now+timedelta(seconds=8),remaining=lambda:6.,guard=lambda:None,native_reader=point)
    assert len(calls)==3 and len({row['assessed_at'] for row in calls})==1
    assert {row['stream'] for row in calls}=={row[0] for row in STREAMS.values()}
    assert result['power_receipt']['snapshot']['domains']['energy']['charger_phase']['value']=='float'
    assert all(connection.closed for connection in connections)


@pytest.mark.parametrize('damage',['expiry','mutation'])
def test_projection_final_numeric_checkpoint_preserves_expiry_and_file_custody(tmp_path,monkeypatch,damage):
    import weather_temperature_sources as points
    source=codec.build_shared_temperature_source(**fixture.request([(fixture.AT,fixture.envelope(fixture.AT))]))
    path,source=fixture.retain(codec,tmp_path/'raw',source)
    calls=[];build=points.build_temperature_source
    def packet(**kwargs):
        value=build(**kwargs);calls.append(1);return value
    monkeypatch.setattr(points,'build_temperature_source',packet)
    def guard():
        if len(calls)==3:
            if damage=='expiry':return 0.
            path.write_bytes(path.read_bytes()+b' ')
        return 6.
    with pytest.raises(ValueError):shared_temperature_points(source,guard=guard)
    assert len(calls)==3


@pytest.mark.parametrize('kind,expected',[
    ('same',['native']),('different',['native','outer']),('arbitrary',['native','native'])])
def test_collection_budget_checks_each_distinct_guard_once(tmp_path,monkeypatch,kind,expected):
    from household.thermal_inputs import CollectionLease
    from dataclasses import FrozenInstanceError
    adapter,backend,requests,_=backend_fixture(tmp_path,monkeypatch)
    events=[];refuse=[False]
    def native():
        events.append('native')
        if refuse[0]:raise ValueError('original guard refused')
    def outer():events.append('outer')
    backend.budget.guard=native
    if kind=='arbitrary':remaining=lambda:(native(),6.)[1]
    else:
        remaining=CollectionLease(lambda:6.,native if kind=='same' else outer)
        with pytest.raises(FrozenInstanceError):remaining.guard=outer
    adapter(**dict(requests['air'],remaining_timeout=remaining))
    events.clear();assert 0<backend.budget.remaining()<=6
    assert events==expected
    refuse[0]=True
    with pytest.raises(ValueError,match='original guard refused'):backend.budget.remaining()


def test_collection_lease_never_renews_original_deadline(monkeypatch):
    import time
    from household.thermal_inputs import CollectionLease
    now=[100.];monkeypatch.setattr(time,'monotonic',lambda:now[0])
    calls=[];lease=CollectionLease(lambda:10.,lambda:calls.append(True))
    now[0]=109.;assert lease()==1.
    now[0]=110.
    with pytest.raises(ValueError,match='collection deadline elapsed'):lease()
    assert calls==[True,True]
