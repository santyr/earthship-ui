"""Exact immutable request custody, original dependencies and ordinary bounds."""
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from copy import deepcopy
from types import SimpleNamespace
import os
import pytest
from household.codec import canonical,identity
from household.observation_request import retain_request,read_request,validate
from household.observation_update_storage import retain_observation_update
from household.weather_originals import archive_inventory,encode_input_blob
from household.state_publication import assemble_household_state,publish_household_state
from household.state_fields import build_household_snapshot
from household.state_archive_catalog import capture
from test_household_observation_update import prepare

now=lambda:datetime.now(timezone.utc)


@pytest.fixture
def request_case(tmp_path):
    at=now();root=tmp_path/'store'
    snapshot=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'fixture'},
        operating_context={},as_of=(at-timedelta(seconds=5)).isoformat(),known_at=(at-timedelta(seconds=5)).isoformat(),
        temporal_policy={'groups':{}},code_revision='c'*40,config_revision='b'*64)
    previous=assemble_household_state(snapshot=snapshot,forecast=None,advisories=None,history={},applicability={},
        previous_state=None,now=at.isoformat())
    publish_household_state(previous,store=root,expected_current_id=None,guard=lambda:None)
    update=prepare(expected_previous_state_id=previous['state_id'],prepared_at=now().isoformat())
    ref=retain_observation_update(update,store=root,clock_now=now,guard=lambda:None)
    recorded=now()
    kwargs=dict(store=root,retention=ref,selected=dict(stage='/tmp/retained-observation-fixture',deployment_sha256='d'*64),
        producer_revision='c'*40,source_binding_sha256='e'*64,started_at=at.isoformat(),
        expires_at=(at+timedelta(seconds=80)).isoformat(),clock_now=lambda:recorded,guard=lambda:None,maximum_store_bytes=16*1024**2)
    return kwargs,update


def files(root):return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def put(root,value):
    raw=canonical(value);pin=sha256(raw).hexdigest();path=root/'weather-blobs'/(pin+'.json')
    path.write_bytes(encode_input_blob(raw));path.chmod(0o600);return pin


def test_exact_request_custody_and_idempotent_retention(request_case):
    kwargs,update=request_case;root=kwargs['store'];originals=files(root)
    pin,request=retain_request(**kwargs)
    assert read_request(root,pin,guard=lambda:None)==(request,update)
    assert request['automatic_actuation'] is False
    before=files(root);signature=(root/'weather-blobs'/(pin+'.json')).stat()
    assert retain_request(**kwargs)==(pin,request) and files(root)==before
    assert (root/'weather-blobs'/(pin+'.json')).stat().st_mtime_ns==signature.st_mtime_ns
    assert all(before[p]==raw for p,raw in originals.items())
    assert not (root/'observation-ready.json').exists()


def test_request_cannot_rebind_older_preparation_to_new_opportunity(request_case):
    kwargs,_=request_case;before=files(kwargs['store'])
    kwargs['started_at']=kwargs['retention']['retained_at']
    with pytest.raises(ValueError,match='original opportunity'):retain_request(**kwargs)
    assert files(kwargs['store'])==before


def test_expiry_during_retention_does_not_return_ready_request(request_case,monkeypatch):
    import household.observation_request as requests
    kwargs,_=request_case;real=requests.retain_under_lock;expired=[];original_clock=kwargs['clock_now']
    def retain(*a,**kw):
        result=real(*a,**kw);expired.append(True);return result
    monkeypatch.setattr(requests,'retain_under_lock',retain)
    kwargs['clock_now']=lambda:datetime.fromisoformat(kwargs['expires_at']) if expired else original_clock()
    with pytest.raises(ValueError,match='request expired'):retain_request(**kwargs)


def test_request_dependency_is_exact_in_flat_paged_and_segmented_catalogs(request_case,tmp_path):
    from household.state_archive_catalog_pages import write_catalog,finish_capture
    from household.state_archive_scan import begin_capture,capture_segment
    kwargs,_=request_case;pin,request=retain_request(**kwargs);flat=capture(kwargs['store'])
    row=next(row for row in flat['objects'] if row['path']=='weather-blobs/'+pin+'.json')
    assert row['required_paths']==['weather-blobs/'+request['retention']['blob_sha256']+'.json']
    assert row['retain_until'] is None
    paged=write_catalog(flat,directory=tmp_path/'pages',page_rows=2)
    assert paged['catalog_id']==flat['catalog_id'] and list(paged['objects'])==flat['objects']
    index=begin_capture(kwargs['store'])
    segments=[capture_segment(index,start=i,stop=min(i+2,len(index['files']))) for i in range(0,len(index['files']),2)]
    raw={segment['start']:canonical(segment) for segment in segments}
    refs=[dict(start=segment['start'],stop=segment['stop'],bytes_sha256=sha256(raw[segment['start']]).hexdigest()) for segment in segments]
    segmented=finish_capture(index,segments=refs,segment_reader=lambda ref:raw[ref['start']],directory=tmp_path/'segments',page_rows=2)
    assert segmented['catalog_id']==flat['catalog_id'] and list(segmented['objects'])==flat['objects']


@pytest.mark.parametrize('damage',['extra','actuation','deadline','future_start','producer','selection','retention'])
def test_closed_original_request_contract_refuses_changes(request_case,damage):
    kwargs,_=request_case;_,request=retain_request(**kwargs);value=deepcopy(request)
    if damage=='extra':value['replacement_inputs']={}
    elif damage=='actuation':value['automatic_actuation']=True
    elif damage=='deadline':value['expires_at']=(datetime.fromisoformat(value['started_at'])+timedelta(seconds=81)).isoformat()
    elif damage=='future_start':value['started_at']=value['expires_at']
    elif damage=='producer':value['producer_revision']='not-a-revision'
    elif damage=='selection':value['selected']['stage']='relative'
    else:value['retention']['update_id']='f'*64
    value['request_id']=identity({k:v for k,v in value.items() if k!='request_id'})
    with pytest.raises(ValueError):validate(value)


def test_mixed_original_refuses_request_read_and_catalog(request_case):
    kwargs,_=request_case;_,request=retain_request(**kwargs);value=deepcopy(request)
    reference=value['retention'];reference['update_id']='f'*64
    reference['receipt_id']=identity({k:v for k,v in reference.items() if k!='receipt_id'})
    value['request_id']=identity({k:v for k,v in value.items() if k!='request_id'})
    pin=put(kwargs['store'],value)
    with pytest.raises(ValueError):read_request(kwargs['store'],pin,guard=lambda:None)
    with pytest.raises(ValueError):capture(kwargs['store'])


@pytest.mark.parametrize('failure',['quota','objects','disk','owner'])
def test_request_retention_uses_existing_archive_bounds(request_case,monkeypatch,failure):
    import household.weather_originals as originals
    import household.observation_request as requests
    kwargs,_=request_case;root=kwargs['store'];before=files(root)
    if failure=='quota':kwargs['maximum_store_bytes']=sum(size for _,size in archive_inventory(root))
    elif failure=='objects':monkeypatch.setattr(originals,'MAX_OBJECTS',len(archive_inventory(root)))
    elif failure=='disk':monkeypatch.setattr(requests.shutil,'disk_usage',lambda path:SimpleNamespace(free=0))
    else:
        def refuse():raise TimeoutError('existing opportunity lost')
        kwargs['guard']=refuse
    with pytest.raises((ValueError,TimeoutError)):retain_request(**kwargs)
    assert files(root)==before


@pytest.mark.parametrize('damage',['missing_request','missing_original','mode','corrupt'])
def test_request_read_requires_original_private_custody(request_case,damage):
    kwargs,_=request_case;pin,request=retain_request(**kwargs);root=kwargs['store']
    path=root/'weather-blobs'/(pin+'.json')
    if damage=='missing_request':path.unlink()
    elif damage=='missing_original':(root/'weather-blobs'/(request['retention']['blob_sha256']+'.json')).unlink()
    elif damage=='mode':path.chmod(0o644)
    else:path.write_bytes(b'{}')
    with pytest.raises((ValueError,FileNotFoundError)):read_request(root,pin,guard=lambda:None)
