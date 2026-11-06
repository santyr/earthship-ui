"""Durable custody replay preserves original bytes, namespace and clocks."""
from hashlib import sha256
import pytest
from household.codec import canonical,identity
from household.state_thermal_custody_results import assemble_thermal_custody,replay_thermal_custody
from test_household_thermal_custody_results import orphan,checked_stream_hash,complete,retained,energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake,case,source_context,originals


@pytest.fixture
def recorded(complete,tmp_path,checked_stream_hash):
    value=assemble_thermal_custody(**complete);path=tmp_path/'assessment.json';raw=canonical(value)
    path.write_bytes(raw);path.chmod(0o600)
    args={k:v for k,v in complete.items() if k!='now'}
    args.update(assessment_path=path,assessment_sha256=sha256(raw).hexdigest())
    return value,args


def test_durable_replay_preserves_original_time_and_identity(recorded):
    value,args=recorded;raw=args['assessment_path'].read_bytes()
    replayed=replay_thermal_custody(**args)
    assert replayed==value and canonical(replayed)==raw
    assert replayed['assessed_at']==value['assessed_at']
    assert not replayed['publication_or_delivery_qualified'] and not replayed['lifecycle_assigned']
    assert not replayed['result_availability_inferred'] and not replayed['collection_authorized']


@pytest.mark.parametrize('damage',['clock','coverage','authority','namespace','nested','extra'])
def test_resealed_durable_assessment_must_reproduce_exactly(recorded,damage):
    value,args=recorded
    if damage=='clock':value['assessed_at']='2000-01-01T00:00:00+00:00'
    elif damage=='coverage':value['thermal_result_count']+=1
    elif damage=='authority':value['collection_authorized']=True
    elif damage=='namespace':value['verifier_binding']['validator_sources_id']='f'*64
    elif damage=='nested':value['preparation_assessment']['preparation_count']+=1
    else:value['renewed_at']=value['assessed_at']
    value['assessment_id']=identity({k:v for k,v in value.items() if k!='assessment_id'})
    raw=canonical(value);args['assessment_path'].write_bytes(raw);args['assessment_sha256']=sha256(raw).hexdigest()
    with pytest.raises(ValueError):replay_thermal_custody(**args)


def test_assessment_rewrite_during_replay_refuses_even_when_bytes_match(recorded):
    _,args=recorded;path=args['assessment_path'];changed=False
    def guard():
        nonlocal changed
        if not changed:path.write_bytes(path.read_bytes());changed=True
    with pytest.raises(ValueError,match='assessment changed during replay'):
        replay_thermal_custody(**args,guard=guard)


def test_changed_assessment_pin_is_refused_before_assembly(recorded,monkeypatch):
    _,args=recorded;args['assessment_sha256']='f'*64
    monkeypatch.setattr('household.state_thermal_custody_results.assemble_thermal_custody',lambda *a,**k:pytest.fail('unpinned assessment assembled'))
    with pytest.raises(ValueError,match='same original thermal assessment bytes'):
        replay_thermal_custody(**args)


def test_independent_thermal_replay_preserves_null_availability(orphan,tmp_path,monkeypatch):
    value=assemble_thermal_custody(**orphan);raw=canonical(value)
    path=tmp_path/'thermal-assessment.json';path.write_bytes(raw);path.chmod(0o600)
    monkeypatch.setattr('native_thermal_forecast._numeric',lambda *a,**k:pytest.fail('replay repeated numerical inference'))
    replayed=replay_thermal_custody(**{k:v for k,v in orphan.items() if k!='now'},
        assessment_path=path,assessment_sha256=sha256(raw).hexdigest())
    assert canonical(replayed)==raw and replayed['independent_thermal_results']==1
    proof=replayed['independent_result_proofs'][0]
    assert proof['original_result_available_at'] is None and not proof['original_result_availability_qualified']
    assert replayed['thermal_result_ids_without_preparation_proof']==value['thermal_result_ids_without_preparation_proof']
