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
    monkeypatch.setattr(worker,'capacity',lambda state,size,guard:admitted.append((state,size)))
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
