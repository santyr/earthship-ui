from datetime import datetime, timezone
from pathlib import Path
from hashlib import sha256
from types import SimpleNamespace
import fcntl
import os
import subprocess
import sys
import pytest
from household.codec import canonical, identity
from household.observation_update_storage import retain_observation_update, read_observation_update, DISK_RESERVE
from household.weather_originals import archive_inventory, encode_input_blob
from household.state_publication import publish_household_state
from test_household_observation_update import prepare
from test_household_state_publication import Publication

now = lambda: datetime.now(timezone.utc)


def retain(update,store,**changes):
    return retain_observation_update(update,store=store,clock_now=now,guard=lambda:None,**changes)


def files(root):
    return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def reseal(reference):
    reference['receipt_id']=identity({k:v for k,v in reference.items() if k!='receipt_id'})
    return reference


def test_retention_returns_exact_originals_without_any_pointer(tmp_path):
    update=prepare();root=tmp_path/'archive';ref=retain(update,root)
    assert read_observation_update(root,ref).content==update.content
    assert set(p.name for p in root.iterdir())=={'publication.lock','weather-blobs'}
    path=root/'weather-blobs'/(ref['blob_sha256']+'.json')
    assert path.read_bytes()==encode_input_blob(update.content)
    assert path.stat().st_mode&0o777==0o600 and root.stat().st_mode&0o777==0o700
    assert ref['update_id']==update.to_dict()['update_id']


def test_duplicate_retention_preserves_bytes_and_file_signature(tmp_path):
    update=prepare();ref=retain(update,tmp_path);before=files(tmp_path)
    second=retain(update,tmp_path)
    assert second['blob_signature']==ref['blob_signature']
    assert files(tmp_path)==before
    assert read_observation_update(tmp_path,ref).content==read_observation_update(tmp_path,second).content


def test_common_quota_counts_existing_other_domain_objects(tmp_path):
    state=Publication().state()
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None)
    update=prepare(expected_previous_state_id=state['state_id'])
    used=sum(size for _,size in archive_inventory(tmp_path));before=files(tmp_path)
    budget=used+len(encode_input_blob(update.content))-1
    with pytest.raises(ValueError,match='shared state retention budget exhausted'):
        retain(update,tmp_path,maximum_store_bytes=budget)
    assert files(tmp_path)==before


def test_disk_reserve_refuses_before_writing_original(tmp_path,monkeypatch):
    import household.observation_update_storage as storage
    monkeypatch.setattr(storage.shutil,'disk_usage',lambda root:SimpleNamespace(free=DISK_RESERVE))
    with pytest.raises(ValueError,match='disk reserve'):retain(prepare(),tmp_path)
    assert not list((tmp_path/'weather-blobs').iterdir())


def test_shared_object_count_limit_stays_authoritative(tmp_path,monkeypatch):
    import household.weather_originals as originals
    state=Publication().state()
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None)
    before=files(tmp_path);monkeypatch.setattr(originals,'MAX_OBJECTS',1)
    with pytest.raises(ValueError,match='object-count'):retain(prepare(),tmp_path)
    assert files(tmp_path)==before


@pytest.mark.parametrize('budget',[True,0,-1,1.5,4*1024**3+1])
def test_invalid_budget_does_not_create_namespace(tmp_path,budget):
    target=tmp_path/'absent'
    with pytest.raises(ValueError,match='retention budget'):retain(prepare(),target,maximum_store_bytes=budget)
    assert not target.exists()


@pytest.mark.parametrize('damage',['schema','update_id','blob','signature','clock','extra','receipt'])
def test_changed_retention_receipts_refuse_original_read(tmp_path,damage):
    ref=retain(prepare(),tmp_path)
    if damage=='schema':ref['schema']='other'
    elif damage=='update_id':ref['update_id']='a'*64
    elif damage=='blob':ref['blob_sha256']='a'*64
    elif damage=='signature':ref['blob_signature'][1]+=1
    elif damage=='clock':ref['retained_at']='2000-01-01T00:00:00Z'
    elif damage=='extra':ref['current_state_id']='a'*64
    else:ref['receipt_id']='a'*64
    if damage!='receipt':reseal(ref)
    with pytest.raises((ValueError,FileNotFoundError)):read_observation_update(tmp_path,ref)


@pytest.mark.parametrize('damage',['bytes','inode','mode','link'])
def test_changed_private_blob_custody_is_detected(tmp_path,damage):
    ref=retain(prepare(),tmp_path);path=tmp_path/'weather-blobs'/(ref['blob_sha256']+'.json')
    if damage=='bytes':path.write_bytes(path.read_bytes()+b' ')
    elif damage=='inode':
        replacement=tmp_path/'replacement';replacement.write_bytes(path.read_bytes());replacement.chmod(0o600)
        os.replace(replacement,path)
    elif damage=='mode':path.chmod(0o644)
    else:os.link(path,tmp_path/'alias')
    with pytest.raises(ValueError):read_observation_update(tmp_path,ref)


def test_reader_rechecks_custody_after_caller_guard(tmp_path):
    ref=retain(prepare(),tmp_path);path=tmp_path/'weather-blobs'/(ref['blob_sha256']+'.json');checks=[]
    def guard():
        checks.append(1)
        if len(checks)==2:path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError):read_observation_update(tmp_path,ref,guard=guard)


def test_retention_rechecks_custody_after_final_caller_guard(tmp_path):
    seen=[]
    def guard():
        paths=list((tmp_path/'weather-blobs').glob('*.json'))
        if paths:
            seen.append(1)
            if len(seen)==2:paths[0].write_bytes(paths[0].read_bytes())
    with pytest.raises(ValueError,match='before custody return'):
        retain_observation_update(prepare(),store=tmp_path,clock_now=now,guard=guard)


def test_existing_publication_lock_excludes_retention(tmp_path):
    fd=os.open(tmp_path/'publication.lock',os.O_RDWR|os.O_CREAT,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):retain(prepare(),tmp_path)
        assert not list((tmp_path/'weather-blobs').iterdir())
    finally:os.close(fd)


def test_actual_process_exit_leaves_only_durable_unpublished_original(tmp_path):
    update=prepare();capsule=tmp_path/'capsule.json';capsule.write_bytes(update.content)
    root=tmp_path/'archive'
    script='''
import os,sys
from pathlib import Path
from datetime import datetime,timezone
from household.observation_update import PreparedObservationUpdate
from household.observation_update_storage import retain_observation_update
root=Path(sys.argv[2]);update=PreparedObservationUpdate(Path(sys.argv[1]).read_bytes())
def guard():
    if list((root/'weather-blobs').glob('*.json')):os._exit(73)
retain_observation_update(update,store=root,clock_now=lambda:datetime.now(timezone.utc),guard=guard)
'''
    result=subprocess.run([sys.executable,'-c',script,str(capsule),str(root)],capture_output=True,timeout=20)
    assert result.returncode==73,result.stderr
    assert not (root/'current.json').exists() and not (root/'forecast-capture-ready.json').exists()
    original=files(root);ref=retain(update,root)
    assert files(root)==original
    assert read_observation_update(root,ref).content==update.content


def test_catalog_and_paged_transport_preserve_capsule_dependencies(tmp_path):
    from household.state_archive_catalog import capture,protected_plan
    from household.state_archive_catalog_pages import write_catalog,finish_capture
    from household.state_archive_scan import begin_capture,capture_segment
    root=tmp_path/'archive';state=Publication().state()
    publish_household_state(state,store=root,expected_current_id=None,guard=lambda:None)
    update=prepare(expected_previous_state_id=state['state_id']);ref=retain(update,root)
    catalog=capture(root);path='weather-blobs/'+ref['blob_sha256']+'.json'
    row=next(r for r in catalog['objects'] if r['path']==path)
    assert row['required_paths']==[]
    assert row['historical_paths']==['objects/'+state['state_id']+'.json']
    assert {'kind':'producer_revision','id':'c'*40} in row['external_references']
    assert {'kind':'observation_decoder_runtime','id':'d'*64} in row['external_references']
    assert row['retain_until'] is None
    pages=write_catalog(catalog,directory=tmp_path/'pages',page_rows=1)
    assert pages['catalog_id']==catalog['catalog_id'] and list(pages['objects'])==catalog['objects']
    plan=protected_plan(pages,now=now().isoformat())
    assert plan['collection_candidates']==[] and not plan['execution_authorized']
    index=begin_capture(root);references=[];segments={}
    for start in range(0,len(index['files']),2):
        stop=min(start+2,len(index['files']))
        wire=canonical(capture_segment(index,start=start,stop=stop));segments[start]=wire
        references.append(dict(start=start,stop=stop,bytes_sha256=sha256(wire).hexdigest()))
    segmented=finish_capture(index,segments=references,segment_reader=lambda ref:segments[ref['start']],
        directory=tmp_path/'segmented-pages',page_rows=1)
    assert segmented['catalog_id']==catalog['catalog_id']
    assert list(segmented['objects'])==catalog['objects']


def test_catalog_refuses_resealed_invalid_observation_payload(tmp_path):
    from household.state_archive_catalog import capture
    root=tmp_path/'archive';state=Publication().state()
    publish_household_state(state,store=root,expected_current_id=None,guard=lambda:None)
    value=prepare().to_dict();value['snapshot']['fields']['energy/battery_bank/dc_power/terminal']['value']=1
    value['update_id']=identity({k:v for k,v in value.items() if k!='update_id'})
    raw=canonical(value);directory=root/'weather-blobs';directory.mkdir(mode=0o700)
    path=directory/(sha256(raw).hexdigest()+'.json');path.write_bytes(encode_input_blob(raw));path.chmod(0o600)
    with pytest.raises(ValueError,match='observation update replay differs'):capture(root)
