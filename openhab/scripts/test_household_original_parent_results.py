"""Complete custody assembly and forged/partial result refusal; synthetic data."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from pathlib import Path
import pytest
from household.codec import canonical,identity
from household.state_archive_catalog import capture,signature
from household.state_archive_snapshot import capture_snapshot
from household.state_archive_scan import _sources
from household.state_original_parent_custody import OriginalParentCustody
from test_household_original_parent_custody import retained,energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake,case,source_context,originals,prepared,copied,numeric_calls


def repin(value,key):value[key]=identity({k:v for k,v in value.items() if k!=key});return value


def inputs(catalog,path,pin,tmp_path,object_ids):
    context=OriginalParentCustody(catalog,snapshot_path=path,snapshot_sha256=pin)
    sources=_sources(lambda:None);manifest=dict(source_count=len(sources),source_revision='a'*40,
        sources={'openhab/scripts/'+name:row['bytes_sha256'] for name,row in sources.items()})
    manifest_path=tmp_path/'worker-manifest.json';raw=canonical(manifest);manifest_path.write_bytes(raw);manifest_path.chmod(0o600)
    targets=[dict(object_id=object_id,path=context.ids[object_id],bytes_sha256=context.rows[context.ids[object_id]]['bytes_sha256'],
        payload_schema='earthship-independent-forecast-preparation/v1') for object_id in object_ids]
    proofs=[context.validate_preparation(pin) for pin in object_ids]
    for target,proof in zip(targets,proofs):target['payload_schema']=proof['payload_schema']
    index=repin(dict(schema='earthship-preparation-parent-custody-index/v1',binding=context.binding,inventory_id='b'*64,
        source_manifest_sha256=sha256(raw).hexdigest(),targets=targets,production_modified=False,collection_authorized=False),'index_id')
    at=datetime.now(timezone.utc).isoformat()
    batches=[] if not proofs else [repin(dict(schema='earthship-preparation-parent-custody-batch/v1',at=at,status='success',
        index_id=index['index_id'],start=0,stop=len(proofs),proofs=proofs,initialization_seconds=1.,record_seconds=[1.]*len(proofs),
        elapsed_seconds=2.,script_sha256='c'*64,source_revision=manifest['source_revision'],source_count=len(sources),
        all_source_hashes_rechecked=True,rusage_maxrss_kib=1,production_modified=False,collection_authorized=False,
        resources={'memory.max':'1073741824','memory.peak':'1','memory.events':'low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\noom_group_kill 0\n','pids.events':'max 0\n'}),'batch_id')]
    return dict(catalog=catalog,index=index,batches=batches,worker_manifest_path=manifest_path,
        worker_manifest_sha256=sha256(raw).hexdigest(),now=(datetime.now(timezone.utc)+timedelta(seconds=1)).isoformat())


@pytest.fixture
def complete(retained,tmp_path):
    _,(catalog,path,pin,object_id)=retained;return inputs(catalog,path,pin,tmp_path,[object_id])


def assemble(args,**changes):
    from household.state_original_parent_results import assemble_parent_custody
    return assemble_parent_custody(**(args|changes))


def test_complete_results_rebind_original_identity_without_repeating_worker(complete,monkeypatch):
    def forbidden(*a,**kw):pytest.fail('heavy worker validation repeated in assembly')
    monkeypatch.setattr('household.forecast_originals.validate_original',forbidden)
    result=assemble(complete);proof=complete['batches'][0]['proofs'][0]
    assert result['preparation_count']==1 and result['complete_preparation_coverage_qualified']
    assert result['preparations'][0]['prepared_at']==proof['prepared_at']
    assert result['preparations'][0]['bundle_id']==proof['bundle_id']
    assert result['thermal_result_count']==0 and result['complete_thermal_result_coverage_qualified']
    assert not result['collection_authorized'] and not result['operational_policy_selected'] and not result['lifecycle_assigned']
    assert not result['complete_live_ownership_qualified'] and not result['numerical_inference_executed']


def test_explicit_streaming_mode_changes_only_verifier_read_contract(complete,monkeypatch):
    from household import state_original_hash
    seen=[]
    def original_hash(path,*,expected_signature,guard):
        guard();assert signature(path)==expected_signature;seen.append(path)
        return sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(state_original_hash,'original_sha256',original_hash)
    ordinary=assemble(complete)
    streamed=assemble(complete,original_hash_mode='rwf_dontcache/v1')
    assert seen and streamed['schema']=='earthship-complete-preparation-custody-assessment/v2'
    assert streamed['original_hash_mode']=='rwf_dontcache/v1'
    ignored={'schema','assessment_id','original_hash_mode'}
    assert {k:v for k,v in ordinary.items() if k not in ignored}=={k:v for k,v in streamed.items() if k not in ignored}


def test_unknown_original_read_mode_refused(complete):
    with pytest.raises(ValueError,match='supported original hash mode'):
        assemble(complete,original_hash_mode='assume-cached')


@pytest.mark.parametrize('damage',['gap','duplicate','clock','bundle','parents','source','resource','empty-resource','authority','thermal'])
def test_resealed_incomplete_or_invented_worker_result_refused(complete,damage):
    batch=complete['batches'][0];proof=batch['proofs'][0]
    if damage=='gap':complete['batches']=[]
    elif damage=='duplicate':complete['batches'].append(deepcopy(batch))
    elif damage=='clock':proof['prepared_at']=complete['now']
    elif damage=='bundle':proof['bundle_id']='f'*64
    elif damage=='parents':proof['parent_object_ids']=[]
    elif damage=='source':batch['source_revision']='f'*40
    elif damage=='resource':batch['resources']['memory.events']=batch['resources']['memory.events'].replace('max 0','max 1')
    elif damage=='empty-resource':batch['resources']['memory.events']=''
    elif damage=='authority':proof['collection_authorized']=True
    else:proof['thermal_result']={'object_id':'f'*64}
    repin(proof,'proof_id');repin(batch,'batch_id')
    with pytest.raises(ValueError):assemble(complete)


def test_omitted_indexed_payload_cannot_be_reported_as_empty_complete_archive(complete):
    complete['index']['targets']=[];repin(complete['index'],'index_id');complete['batches']=[]
    with pytest.raises(ValueError,match='payload inventory'):assemble(complete)


def test_incomplete_resealed_manifest_cannot_replace_actual_worker_sources(complete):
    import json
    path=complete['worker_manifest_path'];manifest=json.loads(path.read_bytes());manifest['sources'].pop(next(iter(manifest['sources'])));manifest['source_count']-=1
    raw=canonical(manifest);path.write_bytes(raw);pin=sha256(raw).hexdigest()
    complete['worker_manifest_sha256']=pin;complete['index']['source_manifest_sha256']=pin;repin(complete['index'],'index_id')
    for batch in complete['batches']:batch['index_id']=complete['index']['index_id'];repin(batch,'batch_id')
    with pytest.raises(ValueError,match='worker validation sources'):assemble(complete)


def test_input_mutations_in_callbacks_do_not_change_detached_coverage(complete):
    expected=assemble(complete)
    def mutate():complete['index']['targets'].clear();complete['batches'].clear()
    assert assemble(complete,guard=mutate)==expected


def test_thermal_result_without_preparation_is_explicitly_uncovered(case,tmp_path):
    session,q,frozen,value,physical=prepared(case)
    root=case[1].store;destination=tmp_path/'dated-result-only'
    capture_snapshot(root,destination=destination,maximum_store_bytes=16*1024**2)
    catalog=capture(destination/'archive');path=destination/'SNAPSHOT.json'
    args=inputs(catalog,path,sha256(path.read_bytes()).hexdigest(),tmp_path,[])
    result=assemble(args)
    assert result['preparation_count']==0 and result['complete_preparation_coverage_qualified']
    assert result['thermal_result_count']==1 and not result['complete_thermal_result_coverage_qualified']
    assert len(result['thermal_result_ids_without_preparation_proof'])==1 and result['thermal_results']==[]


def test_paired_thermal_result_is_rebound_without_another_kernel(case,tmp_path):
    with numeric_calls() as calls:
        session,q,frozen,value,physical=prepared(case)
        session.publish(physical_state=physical,store=case[1].store,maximum_store_bytes=16*1024**2)
        catalog,path,pin,object_id=copied(case[1].store,value,tmp_path)
        args=inputs(catalog,path,pin,tmp_path,[object_id]);result=assemble(args)
        assert calls['numeric']==1
    assert result['thermal_result_count']==1 and result['complete_thermal_result_coverage_qualified']
    assert result['thermal_result_ids_without_preparation_proof']==[]
    assert result['thermal_results'][0]['computed_at']==value['thermal']['computed_at']
    assert result['thermal_results'][0]['preparation_ids']==[object_id]


def test_closed_package_can_include_pinned_non_namespace_files(complete):
    import json
    path=complete['worker_manifest_path'];manifest=json.loads(path.read_bytes())
    base=Path(complete['index']['binding']['validator_root']).parent.parent
    name='docs/operations/weathernext3-capabilities/deployment-policy.json'
    manifest['sources'][name]=sha256((base/name).read_bytes()).hexdigest();manifest['source_count']+=1
    raw=canonical(manifest);path.write_bytes(raw);pin=sha256(raw).hexdigest()
    complete['worker_manifest_sha256']=pin;complete['index']['source_manifest_sha256']=pin;repin(complete['index'],'index_id')
    for batch in complete['batches']:
        batch['source_count']=manifest['source_count'];batch['index_id']=complete['index']['index_id'];repin(batch,'batch_id')
    assert assemble(complete)['complete_preparation_coverage_qualified']
