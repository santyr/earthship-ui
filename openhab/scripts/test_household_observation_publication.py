from datetime import datetime,timezone,timedelta
from hashlib import sha256
import json,os,subprocess,sys
import pytest
from household.codec import canonical,identity
from household.observation_update import assemble_observation_state
from household.observation_update_storage import retain_observation_update
from household.observation_originals import read_snapshot_original,publication_original,BUCKET
from household.state_publication import assemble_household_state,publish_household_state,read_current
from household.state_fields import build_household_snapshot
from household.weather_originals import archive_inventory
from test_household_observation_update import prepare
from test_household_power_snapshot import NOW,inputs,build

now=lambda:datetime.now(timezone.utc)


def reseal(state):
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'});return state


def files(root):return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def fixture(root,with_forecast=False):
    from test_household_state_openhab_views import forecast_state
    snapshot=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'fixture'},
        operating_context={},as_of=NOW.isoformat(),known_at=NOW.isoformat(),temporal_policy={'groups':{}},
        code_revision='c'*40,config_revision='b'*64)
    previous=assemble_household_state(snapshot=snapshot,
        forecast=forecast_state()['forecast'] if with_forecast else None,advisories=None,
        history={},applicability={},previous_state=None,now=now().isoformat())
    publish_household_state(previous,store=root,expected_current_id=None,guard=lambda:None)
    update=prepare(expected_previous_state_id=previous['state_id'])
    reference=retain_observation_update(update,store=root,clock_now=now,guard=lambda:None)
    state=assemble_observation_state(update,previous_state=previous,advisories=None,history={},now=now().isoformat())
    return previous,update,reference,state


def publish(root,state,reference=None,**extra):
    return publish_household_state(state,store=root,expected_current_id=state['previous_state_id'],
        observation_retention=reference,guard=lambda:None,**extra)


def test_original_marker_is_durable_before_pointer_and_forecast_unchanged(tmp_path):
    previous,update,reference,state=fixture(tmp_path,with_forecast=True);checked=[]
    def before_pointer(candidate):
        marker,retained=read_snapshot_original(tmp_path,candidate['snapshot']['snapshot_id'])
        assert retained.content==update.content and marker['retention']==reference
        assert read_current(tmp_path)==previous;checked.append(True)
    assert publish(tmp_path,state,reference,before_pointer=before_pointer)==state
    assert checked==[True] and read_current(tmp_path)==state
    assert state['forecast']==previous['forecast']
    assert state['snapshot']['operating_context'].keys()=={'original_snapshot_id','bank_configuration'}
    assert state['automatic_actuation'] is False


def test_missing_custody_cannot_expose_observation_state(tmp_path):
    previous,_,_,state=fixture(tmp_path);before=files(tmp_path)
    with pytest.raises(ValueError,match='retained observation original required'):publish(tmp_path,state)
    assert read_current(tmp_path)==previous and files(tmp_path)==before


def test_source_receipt_cannot_be_silently_ignored(tmp_path):
    previous,_,reference,state=fixture(tmp_path)
    del state['component_status']['observation_original'];reseal(state)
    with pytest.raises(ValueError,match='declared original dependency'):publish(tmp_path,state,reference)
    assert read_current(tmp_path)==previous


@pytest.mark.parametrize('damage',['snapshot','producer','availability','predecessor'])
def test_mismatched_originals_refuse_before_pointer(tmp_path,damage):
    previous,update,ref,state=fixture(tmp_path)
    if damage=='snapshot':
        state['snapshot']['operating_context']['bank_configuration']['nominal_bank_kwh']=99
        state['snapshot']['snapshot_id']=identity({k:v for k,v in state['snapshot'].items() if k!='snapshot_id'})
    elif damage=='producer':state['producer_revision']='d'*40
    elif damage=='availability':state['published_at']=state['assembled_at']=(datetime.fromisoformat(ref['retained_at'])-timedelta(microseconds=1)).isoformat()
    else:
        wrong=prepare(expected_previous_state_id='a'*64)
        ref=retain_observation_update(wrong,store=tmp_path,clock_now=now,guard=lambda:None)
        state['published_at']=state['assembled_at']=now().isoformat()
    reseal(state)
    with pytest.raises(ValueError):publish(tmp_path,state,ref)
    assert read_current(tmp_path)==previous


def test_marker_counts_toward_shared_quota_before_any_publication_write(tmp_path):
    previous,_,ref,state=fixture(tmp_path)
    marker=publication_original(state,previous=previous,store=tmp_path,reference=ref)
    limit=sum(size for _,size in archive_inventory(tmp_path))+len(canonical(state))+len(marker)-1
    before=files(tmp_path)
    with pytest.raises(ValueError,match='retention budget'):publish(tmp_path,state,ref,maximum_store_bytes=limit)
    assert files(tmp_path)==before and read_current(tmp_path)==previous


def test_marker_counts_toward_shared_object_limit(tmp_path,monkeypatch):
    import household.weather_originals as originals
    previous,_,ref,state=fixture(tmp_path);before=files(tmp_path)
    monkeypatch.setattr(originals,'MAX_OBJECTS',3)
    with pytest.raises(ValueError,match='object-count'):publish(tmp_path,state,ref)
    assert files(tmp_path)==before and read_current(tmp_path)==previous


def test_marker_disk_allowance_is_preserved(tmp_path,monkeypatch):
    from types import SimpleNamespace
    import household.state_publication as publication
    previous,_,ref,state=fixture(tmp_path)
    marker=publication_original(state,previous=previous,store=tmp_path,reference=ref)
    free=2*len(canonical(state))+len(marker)+32*1024**2-1
    monkeypatch.setattr(publication.shutil,'disk_usage',lambda root:SimpleNamespace(free=free))
    before=files(tmp_path)
    with pytest.raises(ValueError,match='disk reserve'):publish(tmp_path,state,ref)
    assert files(tmp_path)==before and read_current(tmp_path)==previous


def test_later_state_inherits_custody_without_renewing_snapshot_or_marker(tmp_path):
    _,update,ref,first=fixture(tmp_path);publish(tmp_path,first,ref)
    marker_path=tmp_path/BUCKET/(first['snapshot']['snapshot_id']+'.json');raw=marker_path.read_bytes();info=marker_path.stat()
    later=assemble_household_state(snapshot=first['snapshot'],forecast=first['forecast'],advisories=None,
        history={},applicability={},previous_state=first,now=now().isoformat(),producer_revision='d'*40)
    assert later['component_status']['observation_original']==dict(available=True,reason=None)
    assert publish(tmp_path,later)==later
    assert marker_path.read_bytes()==raw and marker_path.stat().st_mtime_ns==info.st_mtime_ns
    assert read_snapshot_original(tmp_path,later['snapshot']['snapshot_id'])[1].content==update.content


def test_unchanged_snapshot_cannot_drop_its_original_dependency(tmp_path):
    _,_,ref,first=fixture(tmp_path);publish(tmp_path,first,ref)
    later=assemble_household_state(snapshot=first['snapshot'],forecast=None,advisories=None,history={},
        applicability={},previous_state=first,now=now().isoformat())
    del later['component_status']['observation_original'];reseal(later)
    with pytest.raises(ValueError,match='cannot drop'):publish(tmp_path,later)
    assert read_current(tmp_path)==first


def test_retry_after_pre_pointer_failure_reuses_original_marker(tmp_path):
    previous,_,ref,state=fixture(tmp_path)
    def fail(candidate):raise TimeoutError('fixture interruption before pointer')
    with pytest.raises(TimeoutError):publish(tmp_path,state,ref,before_pointer=fail)
    marker_path=tmp_path/BUCKET/(state['snapshot']['snapshot_id']+'.json');raw=marker_path.read_bytes();info=marker_path.stat()
    assert read_current(tmp_path)==previous
    publish(tmp_path,state,ref)
    assert marker_path.read_bytes()==raw and marker_path.stat().st_mtime_ns==info.st_mtime_ns


def test_final_pointer_check_refuses_changed_marker(tmp_path):
    previous,_,ref,state=fixture(tmp_path)
    def change(candidate):
        path=tmp_path/BUCKET/(candidate['snapshot']['snapshot_id']+'.json');path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError):publish(tmp_path,state,ref,before_pointer=change)
    assert read_current(tmp_path)==previous


def test_missing_blob_is_not_repaired_by_replacing_existing_marker(tmp_path):
    _,_,ref,state=fixture(tmp_path);publish(tmp_path,state,ref)
    (tmp_path/'weather-blobs'/(ref['blob_sha256']+'.json')).unlink()
    later=assemble_household_state(snapshot=state['snapshot'],forecast=None,advisories=None,history={},
        applicability={},previous_state=state,now=now().isoformat())
    with pytest.raises(FileNotFoundError):publish(tmp_path,later,ref)
    assert read_current(tmp_path)==state


def test_catalog_links_current_state_through_marker_to_capsule(tmp_path):
    from household.state_archive_catalog import capture,protected_plan
    from household.state_archive_catalog_pages import write_catalog
    root=tmp_path/'archive';_,_,ref,state=fixture(root);publish(root,state,ref)
    catalog=capture(root);rows={r['path']:r for r in catalog['objects']}
    marker=BUCKET+'/'+state['snapshot']['snapshot_id']+'.json';blob='weather-blobs/'+ref['blob_sha256']+'.json'
    assert marker in rows['objects/'+state['state_id']+'.json']['required_paths']
    assert rows[marker]['required_paths']==[blob]
    pages=write_catalog(catalog,directory=tmp_path/'pages',page_rows=1)
    assert list(pages['objects'])==catalog['objects']
    assert protected_plan(pages,now=now().isoformat())['collection_candidates']==[]
    (root/marker).unlink()
    with pytest.raises(ValueError,match='missing internal archive dependency'):capture(root)


def test_catalog_refuses_a_marker_for_another_valid_capsule(tmp_path):
    from household.state_archive_catalog import capture
    previous,_,ref,state=fixture(tmp_path);publish(tmp_path,state,ref)
    other=prepare(expected_previous_state_id=previous['state_id'],producer_revision='d'*40)
    other_ref=retain_observation_update(other,store=tmp_path,clock_now=now,guard=lambda:None)
    path=tmp_path/BUCKET/(state['snapshot']['snapshot_id']+'.json');marker=json.loads(path.read_bytes())
    marker['retention']=other_ref;marker['update_id']=other.to_dict()['update_id']
    marker['marker_id']=identity({k:v for k,v in marker.items() if k!='marker_id'});path.write_bytes(canonical(marker))
    with pytest.raises(ValueError,match='snapshot differs from capsule'):capture(tmp_path)


@pytest.mark.parametrize('section',[
    dict(available=False,reason=None),dict(available=True,reason='unbound'),dict(available=1,reason=None),
])
def test_original_dependency_cannot_have_ambiguous_status(tmp_path,section):
    previous,_,ref,state=fixture(tmp_path);state['component_status']['observation_original']=section;reseal(state)
    with pytest.raises(ValueError):publish(tmp_path,state,ref)
    assert read_current(tmp_path)==previous


def test_competing_preparations_cannot_replace_a_newer_commit(tmp_path):
    previous,_,ref,first=fixture(tmp_path)
    other=prepare(expected_previous_state_id=previous['state_id'],prepared_at=(NOW+timedelta(seconds=3)).isoformat())
    other_ref=retain_observation_update(other,store=tmp_path,clock_now=now,guard=lambda:None)
    second=assemble_observation_state(other,previous_state=previous,advisories=None,history={},now=now().isoformat())
    publish(tmp_path,first,ref)
    with pytest.raises(ValueError,match='predecessor changed'):publish(tmp_path,second,other_ref)
    assert read_current(tmp_path)==first
    assert not (tmp_path/BUCKET/(second['snapshot']['snapshot_id']+'.json')).exists()


def test_no_model_or_advice_evaluation_in_observation_publication(tmp_path,monkeypatch):
    import household.forecast_graph as graph
    import household.advisories as advice
    previous,update,ref,_=fixture(tmp_path,with_forecast=True)
    def forbidden(*args,**kwargs):pytest.fail('model/advice evaluation inside source publication')
    monkeypatch.setattr(graph,'evaluate_forecast_products',forbidden)
    monkeypatch.setattr(advice,'coordinate_advice',forbidden)
    state=assemble_observation_state(update,previous_state=previous,advisories=None,history={},now=now().isoformat())
    publish(tmp_path,state,ref)
    assert state['forecast']==previous['forecast']


def test_reordered_native_fields_refuse_even_when_preparation_clock_advances(tmp_path):
    _,_,ref,first=fixture(tmp_path);publish(tmp_path,first,ref)
    source=inputs();row=source['power_sources'][0];raw=json.loads(row['raw'])
    for field in raw['fields'].values():field['observedAt']-=1000;field['validUntil']-=1000
    row['raw']=json.dumps(raw);row['expected_sha256']=sha256(row['raw'].encode()).hexdigest()
    update=prepare(power_receipt=build(source),expected_previous_state_id=first['state_id'],prepared_at=(NOW+timedelta(seconds=4)).isoformat())
    with pytest.raises(ValueError,match='reordered native observation'):
        assemble_observation_state(update,previous_state=first,advisories=None,history={},now=now().isoformat())
    reference=retain_observation_update(update,store=tmp_path,clock_now=now,guard=lambda:None)
    candidate=assemble_household_state(snapshot=update.snapshot(),forecast=first['forecast'],advisories=None,
        history={},applicability={},previous_state=first,now=now().isoformat())
    candidate['component_status']['observation_original']=dict(available=True,reason=None);reseal(candidate)
    with pytest.raises(ValueError,match='reordered native observation'):publish(tmp_path,candidate,reference)
    assert read_current(tmp_path)==first


def test_actual_process_exit_before_pointer_keeps_old_state_and_retries(tmp_path):
    root=tmp_path/'archive';previous,_,ref,state=fixture(root)
    source=tmp_path/'request.json';source.write_bytes(canonical(dict(state=state,reference=ref)))
    script='''
from pathlib import Path
import os,sys,json
from household.state_publication import publish_household_state
data=json.loads(Path(sys.argv[1]).read_bytes())
publish_household_state(data['state'],store=Path(sys.argv[2]),expected_current_id=data['state']['previous_state_id'],
 observation_retention=data['reference'],guard=lambda:None,before_pointer=lambda state:os._exit(73))
'''
    result=subprocess.run([sys.executable,'-c',script,str(source),str(root)],capture_output=True,timeout=20)
    assert result.returncode==73,result.stderr
    assert read_current(root)==previous
    marker_path=root/BUCKET/(state['snapshot']['snapshot_id']+'.json');original=marker_path.read_bytes()
    publish(root,state,ref)
    assert read_current(root)==state and marker_path.read_bytes()==original


def test_actual_exit_after_pointer_preserves_published_truth(tmp_path):
    root=tmp_path/'archive';_,_,ref,state=fixture(root,with_forecast=True)
    source=tmp_path/'request.json';source.write_bytes(canonical(dict(state=state,reference=ref)))
    script='''
from pathlib import Path
import os,sys,json
import household.state_publication as publication
data=json.loads(Path(sys.argv[1]).read_bytes());original=publication.read_current
def read(store):
    state=original(store)
    if state is not None and state['state_id']==data['state']['state_id']:os._exit(74)
    return state
publication.read_current=read
publication.publish_household_state(data['state'],store=Path(sys.argv[2]),expected_current_id=data['state']['previous_state_id'],
 observation_retention=data['reference'],guard=lambda:None)
'''
    result=subprocess.run([sys.executable,'-c',script,str(source),str(root)],capture_output=True,timeout=20)
    assert result.returncode==74,result.stderr
    assert read_current(root)==state
    assert read_snapshot_original(root,state['snapshot']['snapshot_id'])[0]['retention']==ref
    before=files(root)
    with pytest.raises(ValueError,match='predecessor changed'):publish(root,state,ref)
    assert read_current(root)==state and files(root)==before
