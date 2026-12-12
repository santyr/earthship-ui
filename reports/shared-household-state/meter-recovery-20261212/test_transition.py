from types import SimpleNamespace

import pytest
import transition as tx
from test_rehearsal import sample, KEY


def fixture(root, monkeypatch):
    index = root/'outcomes'/tx.schedule.INDEX_NAME
    index.parent.mkdir(mode=0o700)
    (root/'forecasts').mkdir(mode=0o700)
    tx._write_new(index,sample())
    data = b'preserve my report'
    pin = tx.sha256(data).hexdigest()
    dest = index.parent/(pin+tx.schedule.SUFFIX)
    marker = root/'forecasts'/('c'*64+'.multiday-retention-v2.json')
    ref = dict(marker_path=str(marker),marker_sha256='c'*64,report_path=str(dest),report_sha256=pin)
    evidence = root.parent/(root.name+'-evidence')
    evidence.mkdir(mode=0o700)
    selection = SimpleNamespace(id='d'*64,verify=lambda:None)
    snap = tx.read_private_file(index,tx.schedule.MAX_INDEX_BYTES)
    def enroll(owner, local, name, guard, selection):
        local['origins'][KEY] = dict(ref,report_path=None,report_sha256=None)
        return True
    monkeypatch.setattr(tx.schedule,'_enroll_marker',enroll)
    monkeypatch.setattr(tx,'verify_added',lambda *args:None)
    return index, dest, (root,selection,snap,{KEY:ref},{dest:data},evidence,lambda:None)


def test_concurrent_change_never_overwritten(tmp_path,monkeypatch):
    index,dest,args = fixture(tmp_path,monkeypatch)
    tx.schedule.save(index,tx.schedule._parse_index(sample(1)))
    with pytest.raises(ValueError,match='concurrent'):
        tx.change(*args)
    assert index.read_bytes() == sample(1) and not dest.exists()


def test_failure_before_index_keeps_original_and_intent(tmp_path,monkeypatch):
    index,dest,args = fixture(tmp_path,monkeypatch)
    def stop(*a,**kw):
        raise OSError('interrupted')
    monkeypatch.setattr(tx.schedule,'_save_index',stop)
    with pytest.raises(OSError,match='interrupted'):
        tx.change(*args)
    evidence = args[5]
    assert index.read_bytes() == sample() and dest.read_bytes() == args[4][dest]
    assert (evidence/'before.json').read_bytes() == sample()
    assert (evidence/'intent.json').exists() and not (evidence/'completed.json').exists()


def test_after_flip_failure_is_distinguishable(tmp_path,monkeypatch):
    index,dest,args = fixture(tmp_path,monkeypatch)
    def stop(*a,**kw):
        raise OSError('sync interrupted')
    original = tx.schedule._sync_index_directory
    monkeypatch.setattr(tx.schedule,'_sync_index_directory',
                        lambda p:stop() if p==index else original(p))
    with pytest.raises(OSError,match='sync interrupted'):
        tx.change(*args)
    assert index.read_bytes() == (args[5]/'after.json').read_bytes()
    assert dest.read_bytes() == args[4][dest]
    assert not (args[5]/'completed.json').exists()


def test_lock_exclusion(tmp_path,monkeypatch):
    index,dest,args = fixture(tmp_path,monkeypatch)
    with tx.collector_lock(index.parent/'worker.lock'):
        with pytest.raises(BlockingIOError):
            tx.change(*args)
    assert index.read_bytes()==sample() and not dest.exists()


def test_rehearsal_binding(tmp_path):
    from pinned_batch import exact_plan
    selection = SimpleNamespace(id='d'*64)
    plan = tx.pins(tmp_path,selection,{KEY: {}})
    forward = dict(plan=plan,reverse=False,completed='yes',before='pre',after='post')
    reverse = dict(plan=plan,reverse=True,completed='yes',before='post',after='pre')
    assert exact_plan(forward,reverse,tmp_path,selection) == plan
    for edits in ({'plan':{}},{'reverse':False},{'after':'wrong'},{'completed':None}):
        with pytest.raises(ValueError,match='mismatch'):
            exact_plan(forward,dict(reverse,**edits),tmp_path,selection)


def test_return_requires_exact_forward_evidence(tmp_path):
    from pinned_batch import check_return
    before, after = sample(),sample(1)
    plan = dict(example='unit')
    intent = dict(plan=plan,reverse=False,before=tx.sha256(before).hexdigest(),after=tx.sha256(after).hexdigest())
    for name,data in [('before',before),('after',after),('intent',tx.canonical(intent))]:
        tx._write_new(tmp_path/(name+'.json'),data)
    check_return(tmp_path,plan,after)
    with pytest.raises(ValueError,match='unconfirmed'):
        check_return(tmp_path,plan,sample(2))
    tx._write_new(tmp_path/'completed.json',tx.canonical(dict(intent,completed='yes')))
    check_return(tmp_path,plan,sample(2))
    with pytest.raises(ValueError,match='different forward'):
        check_return(tmp_path,{},after)
