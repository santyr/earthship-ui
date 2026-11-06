"""Complete thermal custody over synthetic retained originals; no delivery claim."""
from hashlib import sha256
import pytest
from household.codec import identity
from household.state_archive_catalog import capture,signature
from household.state_archive_snapshot import capture_snapshot
from household.state_original_parent_custody import OriginalParentCustody
from household.state_thermal_custody_results import assemble_thermal_custody
from test_household_original_parent_results import inputs,complete,retained,energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake,case,source_context,originals,prepared,copied,numeric_calls


@pytest.fixture(autouse=True)
def checked_stream_hash(monkeypatch):
    def checked(path,*,expected_signature,guard):
        guard();assert signature(path)==expected_signature
        return sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr('household.state_original_hash.original_sha256',checked)


@pytest.fixture
def orphan(case,tmp_path):
    prepared(case)
    destination=tmp_path/'dated-result-only'
    capture_snapshot(case[1].store,destination=destination,maximum_store_bytes=16*1024**2)
    catalog=capture(destination/'archive');path=destination/'SNAPSHOT.json'
    return inputs(catalog,path,sha256(path.read_bytes()).hexdigest(),tmp_path,[])


def assert_boundaries(result):
    assert result['complete_thermal_custody_qualified']
    for key in ('result_availability_inferred','publication_or_delivery_qualified','complete_live_ownership_qualified',
                'operational_policy_selected','lifecycle_assigned','production_modified','collection_authorized',
                'automatic_actuation','original_signatures_substituted','numerical_inference_executed'):
        assert result[key] is False
    assert result['assessment_id']==identity({k:v for k,v in result.items() if k!='assessment_id'})


def test_empty_thermal_inventory_requires_complete_preparation_census(complete):
    result=assemble_thermal_custody(**complete);assert_boundaries(result)
    assert result['thermal_result_count']==result['independent_thermal_results']==0
    assert result['preparation_assessment']['preparation_count']==1


def test_independent_original_completes_coverage_without_inference(orphan,monkeypatch):
    monkeypatch.setattr('native_thermal_forecast._numeric',lambda *a,**k:pytest.fail('numerical inference repeated'))
    result=assemble_thermal_custody(**orphan);assert_boundaries(result)
    assert result['thermal_result_count']==result['independent_thermal_results']==1
    assert result['preparation_linked_thermal_results']==0
    assert len(result['thermal_result_ids_without_preparation_proof'])==1
    proof=result['independent_result_proofs'][0]
    assert proof['original_result_available_at'] is None
    assert not proof['original_result_availability_qualified']
    assert result['thermal_results'][0]['computed_at']==proof['computed_at']
    assert result['thermal_results'][0]['independent_proof_id']==proof['proof_id']


def test_preparation_linked_original_needs_no_independent_restore(case,tmp_path,monkeypatch):
    session,q,frozen,value,physical=prepared(case)
    session.publish(physical_state=physical,store=case[1].store,maximum_store_bytes=16*1024**2)
    catalog,path,pin,object_id=copied(case[1].store,value,tmp_path)
    args=inputs(catalog,path,pin,tmp_path,[object_id])
    monkeypatch.setattr(OriginalParentCustody,'validate_thermal_result',lambda *a:pytest.fail('linked original restored again'))
    result=assemble_thermal_custody(**args);assert_boundaries(result)
    assert result['thermal_result_count']==result['preparation_linked_thermal_results']==1
    assert result['independent_thermal_results']==0
    assert result['thermal_results'][0]['independent_proof_id'] is None


@pytest.mark.parametrize('field,value',[('computed_at','2030-01-01T00:00:00+00:00'),
    ('parent_object_ids',[]),('original_result_available_at','2030-01-01T00:00:00+00:00'),
    ('collection_authorized',True)])
def test_resealed_independent_proof_cannot_invent_clocks_parents_or_authority(orphan,monkeypatch,field,value):
    original=OriginalParentCustody.validate_thermal_result
    def changed(self,pin):
        proof=original(self,pin);proof[field]=value
        proof['proof_id']=identity({k:v for k,v in proof.items() if k!='proof_id'})
        return proof
    monkeypatch.setattr(OriginalParentCustody,'validate_thermal_result',changed)
    with pytest.raises(ValueError,match='same original independent thermal custody proof'):
        assemble_thermal_custody(**orphan)


def test_whole_scope_rejects_same_byte_manifest_rewrite(complete):
    path=complete['worker_manifest_path'];changed=False
    def guard():
        nonlocal changed
        if not changed:path.write_bytes(path.read_bytes());changed=True
    with pytest.raises(ValueError,match='manifest changed'):
        assemble_thermal_custody(**complete,guard=guard)


def test_parent_rewrite_after_final_worker_check_is_refused(complete,monkeypatch):
    import household.state_thermal_custody_results as module
    binding=complete['index']['binding']
    context=OriginalParentCustody(complete['catalog'],snapshot_path=binding['snapshot_path'],snapshot_sha256=binding['snapshot_sha256'])
    name=context.ids[complete['batches'][0]['proofs'][0]['parent_object_ids'][0]]
    path=context.live/name;worker=module._worker
    def rewrite(*args,**kwargs):
        result=worker(*args,**kwargs);path.write_bytes(path.read_bytes());return result
    monkeypatch.setattr(module,'_worker',rewrite)
    with pytest.raises(ValueError,match='parent changed|signature changed'):
        assemble_thermal_custody(**complete)


def test_caller_mutation_does_not_redirect_detached_inputs(complete):
    expected=assemble_thermal_custody(**complete)
    def mutate():complete['index']['targets'].clear();complete['batches'].clear()
    assert assemble_thermal_custody(**complete,guard=mutate)==expected
