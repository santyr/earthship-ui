"""Read-only explicit multiday custody roots, including detached proof refusals."""
from pathlib import Path
from hashlib import sha256
from datetime import timedelta
from copy import deepcopy
import pytest
from household.codec import canonical,identity,loads
from household.multiday_receipt import prepare,retain
from household.state_fields import clock
from household.state_archive_multiday import bind_multiday_candidates,protected_multiday_plan
from test_household_state_horizons import case


@pytest.fixture
def evidence(tmp_path):
    state,source=case();at=clock(state['published_at'])
    value=prepare(state=state,load_source=source,clock=lambda:at)
    owner=tmp_path/'owner';marker=retain(value,store=owner,clock=lambda:at+timedelta(seconds=1),reserve=lambda _:None)
    path=owner/'forecasts'/(value['receipt_id']+'.multiday-retention-v2.json')
    return owner,path,marker


def bind(evidence):
    owner,path,_=evidence
    return bind_multiday_candidates(owner_store=owner,markers=[dict(path=str(path),bytes_sha256=sha256(path.read_bytes()).hexdigest())])


def test_candidate_roots_retain_receipt_and_source_without_numerical_execution(evidence,monkeypatch):
    import household.multiday_receipt as numerical
    monkeypatch.setattr(numerical,'replay',lambda *a,**k:pytest.fail('numerical replay'))
    owner,path,marker=evidence;before={str(p):p.read_bytes() for p in owner.rglob('*') if p.is_file()}
    binding=bind(evidence);assert len(binding['objects'])==3
    plan=protected_multiday_plan(binding,now=marker['available_at'])
    assert len(plan['retained'])==3 and not plan['collection_candidates']
    assert not plan['execution_authorized'] and not binding['namespace_inventory_complete']
    assert before=={str(p):p.read_bytes() for p in owner.rglob('*') if p.is_file()}


@pytest.mark.parametrize('damage',['receipt','source','marker','detached_roots','detached_nodes','permissions','alias'])
def test_drift_or_resealed_detached_proof_cannot_plan(evidence,damage):
    owner,path,marker=evidence;binding=bind(evidence)
    if damage in ('receipt','source'):
        target=Path(marker['receipt_path' if damage=='receipt' else 'runtime_source_path']);target.write_bytes(target.read_bytes()+b' ')
    elif damage=='marker':path.write_bytes(path.read_bytes()+b' ')
    elif damage=='detached_roots':binding['roots']={'pending_multiday_outcome':[]}
    elif damage=='detached_nodes':binding['objects']=[]
    elif damage=='permissions':path.chmod(0o644)
    else:
        original=path.with_suffix('.original');path.rename(original);path.symlink_to(original)
    binding['binding_id']=identity({k:v for k,v in binding.items() if k!='binding_id'})
    with pytest.raises((ValueError,OSError)):protected_multiday_plan(binding,now=marker['available_at'])


def test_owner_and_batch_membership_are_explicit(evidence):
    owner,path,_=evidence;ref=dict(path=str(path),bytes_sha256=sha256(path.read_bytes()).hexdigest())
    for refs in ([],[ref,ref],[ref]*17):
        with pytest.raises(ValueError):bind_multiday_candidates(owner_store=owner,markers=refs)


def test_multiday_custody_is_recognized_under_existing_owner_locks(evidence,tmp_path):
    from household.state_archive_ownership import classify_archive_ownership
    from household.state_retention_partitions import compose_custody_partitions
    owner,path,marker=evidence;binding=bind(evidence);shared=tmp_path/'shared';shared.mkdir(mode=0o700)
    (owner/'outcomes').mkdir(mode=0o700)
    for p in (owner/'worker.lock',owner/'outcomes/worker.lock',shared/'publication.lock'):
        p.write_bytes(b'');p.chmod(0o600)
    composition=compose_custody_partitions([dict(authority='multiday_candidates',artifact=binding,artifact_sha256=identity(binding))])
    scope=classify_archive_ownership(composition,shared_store=shared,calibrated_store=owner)
    assert scope['counts']=={'recognized_immutable_archive':3}
    assert len(scope['required_locks']['calibrated_energy'])==2
    assert not scope['execution_authorized'] and not scope['lifecycle_qualified'] and not scope['namespace_inventory_complete']
