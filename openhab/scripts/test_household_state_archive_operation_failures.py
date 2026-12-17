from pathlib import Path
from hashlib import sha256
from types import SimpleNamespace
from datetime import datetime,timezone
import pytest
import calibrated_score_runtime as runtime
from household.codec import canonical,loads,identity
from household.state_archive_operation_failures import bind_operation_failure,protected_operation_failure_plan
from test_calibrated_score_operation_admission import operation


@pytest.fixture
def failure(operation,monkeypatch):
    args,admitted,worker=operation
    def child(command,**kw):
        result=Path(command[command.index('--result')+1]);result.write_bytes(b'bad original');result.chmod(0o600)
        return SimpleNamespace(returncode=0,stdout=b'',stderr=b'')
    monkeypatch.setattr(runtime.subprocess,'run',child)
    with pytest.raises(ValueError):runtime.model_operation(**args)
    record=next(args['state'].glob('*.model-operation-failure-v1.json'))
    return dict(owner_store=args['state'].parent,record_path=record,record_sha256=sha256(record.read_bytes()).hexdigest(),now=datetime.now(timezone.utc).isoformat())


def test_failure_explanation_protects_request_and_result(failure):
    proof=bind_operation_failure(**failure);assert len(proof['objects'])==3
    plan=protected_operation_failure_plan(proof,now=failure['now']);assert len(plan['retained'])==3 and plan['collection_candidates']==[]
    assert not proof['runtime_originals_qualified'] and not proof['namespace_inventory_complete']


def test_request_drift_invalidates_original_proof(failure):
    proof=bind_operation_failure(**failure);v=loads(failure['record_path'].read_bytes());Path(v['request_path']).write_bytes(b'drift')
    with pytest.raises(ValueError):protected_operation_failure_plan(proof,now=failure['now'])


@pytest.mark.parametrize('damage',['result_path','future','extra_field','oversized_result'])
def test_resealed_detached_record_cannot_supply_missing_custody(failure,damage):
    v=loads(failure['record_path'].read_bytes())
    if damage=='result_path':v['result']['path']=v['request_path']
    elif damage=='future':v['recorded_at']='2099-01-01T00:00:00+00:00'
    elif damage=='extra_field':v['invented_origin']='2026-01-01T00:00:00Z'
    else:v['result']['status']='unqualified_oversized_original'
    v['failure_id']=identity({k:x for k,x in v.items() if k!='failure_id'});raw=canonical(v);pin=sha256(raw).hexdigest();path=failure['record_path'].with_name(pin+'.model-operation-failure-v1.json');path.write_bytes(raw);path.chmod(0o600)
    with pytest.raises(ValueError):bind_operation_failure(**dict(failure,record_path=path,record_sha256=pin))


def test_result_alias_cannot_substitute_an_external_original(failure,tmp_path):
    v=loads(failure['record_path'].read_bytes());path=Path(v['result']['path']);outside=tmp_path/'external';outside.write_bytes(path.read_bytes());outside.chmod(0o600);path.unlink();path.symlink_to(outside)
    with pytest.raises(ValueError,match='original failure result'):bind_operation_failure(**failure)


def test_failure_graph_composes_with_existing_owner_classification(failure,tmp_path):
    from household.state_retention_partitions import compose_custody_partitions,plan_partitioned_retention
    from household.state_archive_ownership import classify_archive_ownership
    owner=failure['owner_store'];shared=tmp_path/'shared';shared.mkdir(mode=0o700)
    for path in [shared/'publication.lock',owner/'worker.lock',owner/'outcomes/worker.lock']:
        path.write_bytes(b'');path.chmod(0o600)
    proof=bind_operation_failure(**failure)
    composition=compose_custody_partitions([dict(authority='operation_failure',artifact=proof,artifact_sha256=identity(proof))])
    ownership=classify_archive_ownership(composition,shared_store=shared,calibrated_store=owner)
    assert ownership['counts']==dict(recognized_immutable_archive=1,protected_owner_control_or_unknown=2)
    assert plan_partitioned_retention(composition,now=failure['now'])['collection_candidates']==[]
