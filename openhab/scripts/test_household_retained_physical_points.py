"""Selected collector reuses earlier raw points without another native query."""
from datetime import timedelta
from types import SimpleNamespace
import pytest
from household.codec import canonical,loads
from thermal_model.temperature_history import STREAMS,POLICY
from weather_temperature_evidence import TemperaturePolicy
from weather_temperature_sources import build_temperature_source
from test_household_cycle_sources import collector_fixture


def points_file(tmp_path,collector,at):
    packets={role:build_temperature_source(rows=[],targets=[at],assessed_at=at,
        stream=stream,policy=TemperaturePolicy(model,sensor,**POLICY),sensor_epoch=collector.phases[stream])
        for role,(stream,model,sensor) in STREAMS.items()}
    path=tmp_path/'earlier-points.json';path.write_bytes(canonical(packets));path.chmod(0o600)
    return path,packets


def test_actual_collector_reuses_original_points_without_temperature_query(tmp_path,monkeypatch):
    import household_cycle_sources as sources
    collector,_,_,connections,now=collector_fixture(tmp_path,monkeypatch)
    def forbidden(**kw):pytest.fail('late physical acquisition queried native history')
    collector.native=forbidden
    cutoff=now-timedelta(seconds=20)
    import test_weather_temperature_source_segments as fixture
    contexts={role:dict(stream=stream,policy=collector.policies[stream],sensor_epoch=collector.phases[stream])
        for role,(stream,_,_) in STREAMS.items()}
    monkeypatch.setattr(fixture,'contexts',lambda:contexts)
    def measured(document):
        for record in document['records'].values():record['temperatureF']=65
    row=fixture.envelope(cutoff,damage=measured)
    packets={role:build_temperature_source(rows=[(cutoff,row)],targets=[cutoff],assessed_at=cutoff,**context)
        for role,context in contexts.items()}
    path=tmp_path/'earlier-points.json';path.write_bytes(canonical(packets));path.chmod(0o600)
    raw=path.read_bytes()
    result=sources.collect_retained_physical_points(collector=collector,points_path=path,
        issue=now+timedelta(seconds=8),remaining=lambda:6.,guard=lambda:None)
    receipt=result['power_receipt'];base=receipt['inputs']['bundle']['base_inputs']
    assert base['as_of']==now.isoformat()
    native=[loads(row['raw']) for row in base['sources'] if row['kind']=='native_temperature']
    assert len(native)==3 and all(p['targets']==[cutoff.isoformat()] for p in native)
    assert receipt['snapshot']['domains']['energy']['inverter_output_w']['value']==1000
    assert receipt['snapshot']['domains']['thermal']['mass_temperature']['value']==65
    assert path.read_bytes()==raw
    assert connections and all(c.closed for c in connections)


@pytest.mark.parametrize('damage',['role','stream','epoch','policy','targets','cutoff','mode','symlink','future','old'])
def test_invalid_original_points_refuse_before_collector(tmp_path,damage):
    import household_cycle_sources as sources
    from datetime import datetime,timezone
    now=datetime(2026,11,3,2,0,tzinfo=timezone.utc)
    def forbidden(**kw):pytest.fail('invalid points entered physical collection')
    class Collector:
        __call__=staticmethod(forbidden)
        phases={stream:'00000000-0000-0000-0000-000000000031' for stream,_,_ in STREAMS.values()}
        policies={stream:TemperaturePolicy(model,sensor,**POLICY) for stream,model,sensor in STREAMS.values()}
        clock=staticmethod(lambda:now)
    path,packets=points_file(tmp_path,Collector,now-timedelta(seconds=20))
    if damage=='role':packets.pop('mass')
    elif damage=='stream':packets['mass']['stream']=packets['air']['stream']
    elif damage=='epoch':packets['air']['sensor_epoch']='00000000-0000-0000-0000-000000000032'
    elif damage=='policy':packets['air']['policy']['validity_seconds']+=1
    elif damage=='targets':packets['air']['targets'].append(now.isoformat())
    elif damage=='cutoff':packets['air']['assessed_at']=now.isoformat()
    elif damage in ('future','old'):
        path,packets=points_file(tmp_path,Collector,now+timedelta(seconds=1) if damage=='future' else now-timedelta(seconds=61))
    path.write_bytes(canonical(packets))
    if damage=='mode':path.chmod(0o644)
    elif damage=='symlink':
        alias=tmp_path/'alias.json';alias.symlink_to(path);path=alias
    with pytest.raises(ValueError):sources.collect_retained_physical_points(collector=Collector(),points_path=path,
        issue=now+timedelta(seconds=8),remaining=lambda:6.,guard=lambda:None)


@pytest.mark.parametrize('damage',['missing','duplicate','request','changed','final_guard'])
def test_original_request_and_terminal_file_binding_cannot_change(tmp_path,damage):
    import household_cycle_sources as sources
    from datetime import datetime,timezone
    now=datetime(2026,11,3,2,0,tzinfo=timezone.utc)
    class Collector:
        phases={stream:'00000000-0000-0000-0000-000000000031' for stream,_,_ in STREAMS.values()}
        policies={stream:TemperaturePolicy(model,sensor,**POLICY) for stream,model,sensor in STREAMS.values()}
        clock=staticmethod(lambda:now)
        def __call__(self,*,issue,remaining,guard,native_reader,native_cutoff):
            roles=list(STREAMS)
            if damage=='missing':roles.pop()
            if damage=='duplicate':roles.append(roles[0])
            for role in roles:
                stream,model,sensor=STREAMS[role]
                request=dict(stream=stream,policy=self.policies[stream],sensor_epoch=self.phases[stream],
                    targets=[native_cutoff],assessed_at=native_cutoff,remaining_timeout=remaining)
                if damage=='request':request['assessed_at']+=timedelta(seconds=1)
                native_reader(**request)
            if damage=='changed':path.write_bytes(path.read_bytes()+b' ')
            state.finished=True
            return {'synthetic':'physical-result'}
    state=SimpleNamespace(finished=False);path,_=points_file(tmp_path,Collector,now-timedelta(seconds=20))
    def guard():
        if damage=='final_guard' and state.finished:path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError):sources.collect_retained_physical_points(collector=Collector(),points_path=path,
        issue=now+timedelta(seconds=8),remaining=lambda:6.,guard=guard)
