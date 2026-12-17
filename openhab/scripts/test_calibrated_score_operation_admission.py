import time,json
from pathlib import Path
from types import SimpleNamespace
import pytest
import calibrated_score_runtime as runtime


@pytest.fixture
def operation(tmp_path,monkeypatch):
    import component_household_worker as worker
    owner=tmp_path/'owner';owner.mkdir(mode=0o700);store=owner/'outcomes';store.mkdir(mode=0o700);admitted=[]
    monkeypatch.setattr(runtime,'producer_interpreter',lambda _: '/supported/python')
    monkeypatch.setattr(worker,'capacity',lambda state,size,guard,write_buckets:admitted.append((state,size,write_buckets)))
    args=dict(producer_root=tmp_path/'producer',mode='origin',inputs={'forecast':{}},state=store,deadline=time.monotonic()+60,guard=lambda:None)
    return args,admitted,worker


@pytest.mark.parametrize('reason',['guard','interpreter','capacity','deadline','postsave_guard'])
def test_preflight_refusal_allocates_no_request(operation,monkeypatch,reason):
    args,admitted,worker=operation
    def refuse(*a,**kw):raise ValueError('fixture refusal')
    if reason=='guard':args['guard']=refuse
    elif reason=='interpreter':monkeypatch.setattr(runtime,'producer_interpreter',refuse)
    elif reason=='capacity':monkeypatch.setattr(worker,'capacity',refuse)
    elif reason=='postsave_guard':
        seen=[]
        def guard():
            seen.append(True)
            if len(seen)==3:refuse()
        args['guard']=guard
    else:args['deadline']=time.monotonic()
    monkeypatch.setattr(runtime.subprocess,'run',lambda *a,**kw:pytest.fail('child started after refusal'))
    with pytest.raises((ValueError,TimeoutError)):runtime.model_operation(**args)
    assert list(args['state'].iterdir())==[]


def test_success_is_admitted_then_cleans_its_operation_files(operation,monkeypatch):
    from household_native_training import save
    args,admitted,worker=operation
    def child(command,**kw):
        assert admitted and admitted[0][0]==args['state'].parent
        assert admitted[0][2]==('outcomes',)
        assert admitted[0][1]>=10*1024**2
        request=Path(command[command.index('--request')+1]);assert request.exists()
        save(Path(command[command.index('--result')+1]),{'result':'original'})
        return SimpleNamespace(returncode=0,stdout=b'',stderr=b'')
    monkeypatch.setattr(runtime.subprocess,'run',child)
    assert runtime.model_operation(**args)=={'result':'original'}
    assert list(args['state'].iterdir())==[]


def test_numerical_refusal_preserves_original_failure_evidence(operation,monkeypatch):
    args,admitted,worker=operation
    monkeypatch.setattr(runtime.subprocess,'run',lambda *a,**kw:SimpleNamespace(returncode=1,stdout=b'',stderr=b'original refusal'))
    with pytest.raises(ValueError,match='producer operation refused'):runtime.model_operation(**args)
    requests=list(args['state'].glob('.model-request-*.json'));assert len(requests)==1
    diagnostic=json.loads((args['state']/'last-model-operation-error.json').read_text())
    assert diagnostic['request_path']==str(requests[0]) and diagnostic['diagnostic']=='original refusal'


@pytest.mark.parametrize('failure',['timeout','malformed_result','missing_result','diagnostic_overflow'])
def test_post_launch_failures_pin_originals(operation,monkeypatch,failure):
    from hashlib import sha256
    args,admitted,worker=operation
    def child(command,**kw):
        result=Path(command[command.index('--result')+1])
        if failure=='timeout':raise runtime.subprocess.TimeoutExpired(command,kw['timeout'])
        if failure=='malformed_result':result.write_bytes(b'{bad original');result.chmod(0o600)
        return SimpleNamespace(returncode=0,stdout=b'x'*32769 if failure=='diagnostic_overflow' else b'',stderr=b'')
    monkeypatch.setattr(runtime.subprocess,'run',child)
    with pytest.raises(Exception):runtime.model_operation(**args)
    evidence=list(args['state'].glob('*.model-operation-failure-v1.json'));assert len(evidence)==1
    value=json.loads(evidence[0].read_text());request=Path(value['request_path'])
    assert request.exists() and sha256(request.read_bytes()).hexdigest()==value['request_sha256']
    assert not value['lifecycle_qualified'] and not value['execution_authorized']
    if failure=='malformed_result':assert sha256(Path(value['result']['path']).read_bytes()).hexdigest()==value['result']['bytes_sha256']
    else:assert value['result'] is None
    pointer=json.loads((args['state']/'last-model-operation-error.json').read_text())
    assert pointer['failure_path']==str(evidence[0]) and pointer['failure_sha256']==sha256(evidence[0].read_bytes()).hexdigest()


def test_real_timed_out_child_is_reaped_and_request_survives(operation,monkeypatch,tmp_path):
    import os,sys
    args,admitted,worker=operation;actual_run=runtime.subprocess.run;pidfile=tmp_path/'child.pid'
    # Controlled process fixture; no numerical producer or database acquisition.
    code='import os,time;from pathlib import Path;Path('+repr(str(pidfile))+').write_text(str(os.getpid()));time.sleep(30)'
    def child(command,**kw):
        return actual_run([sys.executable,'-B','-c',code],capture_output=True,timeout=0.5)
    monkeypatch.setattr(runtime.subprocess,'run',child)
    with pytest.raises(runtime.subprocess.TimeoutExpired):runtime.model_operation(**args)
    assert pidfile.exists()
    with pytest.raises(ProcessLookupError):os.kill(int(pidfile.read_text()),0)
    evidence=next(args['state'].glob('*.model-operation-failure-v1.json'));value=json.loads(evidence.read_text())
    assert value['error_type']=='TimeoutExpired' and Path(value['request_path']).exists()
