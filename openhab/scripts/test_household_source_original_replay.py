"""Real isolated decoder processes over synthetic sources; no model admission claim."""
from pathlib import Path
from hashlib import sha256
from datetime import timedelta
import sys, time
import pytest
from household.codec import canonical
from household.source_handoff_replay import prepare,replay_receipt,OriginalPowerReplay
from test_household_source_handoff import real_runtime_packet,NOW


def producer(tmp_path,monkeypatch):
    from weather_learning.source_bundle import capture_sources
    import household_cycle_deploy as deploy
    import household_native_family as family
    document,runtime=real_runtime_packet(tmp_path);stage=Path(document['producer']['stage'])
    root=Path(__file__).resolve().parents[2]
    for name,raw in capture_sources(root).items():
        path=stage/'sources'/name;path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        path.write_bytes(raw);path.chmod(0o600)
    # Model-family admission is synthetic. Child global imports, source hashes,
    # interpreter bytes, original receipt decoding and protocol are real.
    monkeypatch.setattr(deploy,'verify_stage',lambda *a,**kw:None)
    ref=dict(path=sys.executable,sha256=sha256(Path(sys.executable).resolve().read_bytes()).hexdigest())
    monkeypatch.setattr(family,'selected_interpreter',lambda *a,**kw:dict(ref))
    return document,stage,runtime


def test_original_child_uses_original_globals_and_never_current_decoder(tmp_path,monkeypatch):
    import household.power_snapshot as current
    document,stage,runtime=producer(tmp_path,monkeypatch)
    def forbidden(*a,**kw):pytest.fail('current process decoded original power')
    monkeypatch.setattr(current,'replay_power_snapshot',forbidden)
    value=prepare(document,guard=lambda:None,deadline=time.monotonic()+20)
    assert value.receipt_for(document)==document['sources']['power_receipt']
    proof=value.evidence()
    assert proof['runtime_manifest']==runtime and proof['interpreter']['path']==sys.executable
    assert all(Path(p).is_relative_to(stage/'sources') for p in proof['module_paths'].values())
    from household.source_handoff import source_snapshot
    snapshot=source_snapshot(document,runtime_manifest=runtime,code_revision='d'*40,
        now=(NOW+timedelta(seconds=3)).isoformat(),original_replay=value).to_dict()
    assert snapshot['fields']['energy/battery_bank/dc_power/terminal']['value']==-500
    with pytest.raises(AttributeError):value._content=b'changed'
    with pytest.raises(TypeError):OriginalPowerReplay()


def test_retrospective_replay_cannot_authorize_live_handoff(tmp_path,monkeypatch):
    document,_,_=producer(tmp_path,monkeypatch)
    result=replay_receipt(producer=document['producer'],code_revision=document['code_revision'],
        receipt=document['sources']['power_receipt'],guard=lambda:None)
    assert result.receipt_copy()==document['sources']['power_receipt']
    assert result.evidence()['handoff_id'] is None
    with pytest.raises(ValueError,match='input differs'):result.receipt_for(document)


def test_original_process_rejects_damaged_receipt_without_parent_fallback(tmp_path,monkeypatch):
    document,_,_=producer(tmp_path,monkeypatch)
    receipt=document['sources']['power_receipt'];receipt['snapshot']['domains']['energy']['battery_soc']['value']=1
    with pytest.raises(ValueError,match='process refused'):
        replay_receipt(producer=document['producer'],code_revision=document['code_revision'],
            receipt=receipt,guard=lambda:None)


def test_expired_parent_deadline_starts_no_child(tmp_path,monkeypatch):
    import household.source_handoff_replay as bridge
    document,_,_=producer(tmp_path,monkeypatch)
    monkeypatch.setattr(bridge.subprocess,'run',lambda *a,**kw:pytest.fail('late child started'))
    with pytest.raises(TimeoutError):prepare(document,guard=lambda:None,deadline=time.monotonic()-1)


def test_mismatched_current_runtime_routes_through_pinned_child(tmp_path,monkeypatch):
    import household.source_handoff_worker as worker
    from household.source_handoff import ExecutionRuntimeMismatch,retain
    from household.state_publication import read_current
    document,_,_=producer(tmp_path,monkeypatch);store=tmp_path/'handoffs'
    retain(document,store=store,guard=lambda:None)
    def different(*a,**kw):raise ExecutionRuntimeMismatch('different current decoder')
    monkeypatch.setattr(worker,'verified_runtime',different)
    result=worker.consume(store=store,selected=document['producer'],shared_state_store=tmp_path/'shared',
        producer_revision='d'*40,maximum_store_bytes=16*1024**2,history_store=tmp_path/'history',
        project_openhab=False,clock_now=lambda:NOW+timedelta(seconds=3),guard=lambda:None,
        replay_deadline=time.monotonic()+20)
    assert result['status']=='source_state_published' and result['original_power_replay']['handoff_id']==document['handoff_id']
    assert read_current(tmp_path/'shared')['forecast'] is None


@pytest.mark.parametrize('action', ['socket','process'])
def test_original_child_cannot_acquire_data_or_launch_workers(tmp_path,monkeypatch,action):
    from household.codec import identity
    document,stage,_=producer(tmp_path,monkeypatch)
    path=stage/'sources/openhab/scripts/household/power_snapshot.py'
    attempted="__import__('socket').socket()" if action=='socket' else "__import__('subprocess').run([__import__('sys').executable,'-c','pass'])"
    path.write_text(path.read_text()+"\n_before_guarded_replay=replay_power_snapshot\ndef replay_power_snapshot(*a,**kw):\n    "+attempted+"\n    return _before_guarded_replay(*a,**kw)\n")
    receipt=document['sources']['power_receipt']
    receipt['runtime_manifest']['openhab/scripts/household/power_snapshot.py']=sha256(path.read_bytes()).hexdigest()
    receipt['receipt_sha256']=identity({k:v for k,v in receipt.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError,match='process refused'):
        replay_receipt(producer=document['producer'],code_revision=document['code_revision'],receipt=receipt,guard=lambda:None)


def test_reply_cannot_substitute_another_request_nonce(tmp_path,monkeypatch):
    import household.source_handoff_replay as bridge
    from household.codec import loads,identity
    document,_,_=producer(tmp_path,monkeypatch);original_run=bridge.subprocess.run
    def other_nonce(*a,**kw):
        result=original_run(*a,**kw)
        assert result.returncode==0
        reply=loads(result.stdout);reply['nonce']='0'*32
        reply['reply_sha256']=identity({k:v for k,v in reply.items() if k!='reply_sha256'})
        result.stdout=canonical(reply);return result
    monkeypatch.setattr(bridge.subprocess,'run',other_nonce)
    with pytest.raises(ValueError,match='binding differs'):prepare(document,guard=lambda:None)


def test_decode_elapsed_time_does_not_renew_field_expiry(tmp_path,monkeypatch):
    import household.source_handoff_worker as worker
    import household.source_handoff_replay as bridge
    from household.source_handoff import ExecutionRuntimeMismatch,retain
    from household.state_publication import read_current
    document,_,_=producer(tmp_path,monkeypatch);store=tmp_path/'handoffs';retain(document,store=store,guard=lambda:None)
    now=[NOW+timedelta(seconds=3)];original=bridge.prepare
    def later(*a,**kw):
        result=original(*a,**kw);now[0]=NOW+timedelta(seconds=26);return result
    monkeypatch.setattr(bridge,'prepare',later)
    monkeypatch.setattr(worker,'verified_runtime',lambda *a,**kw:(_ for _ in ()).throw(ExecutionRuntimeMismatch('different')))
    worker.consume(store=store,selected=document['producer'],shared_state_store=tmp_path/'shared',
        producer_revision='d'*40,maximum_store_bytes=16*1024**2,history_store=None,project_openhab=False,
        clock_now=lambda:now[0],guard=lambda:None)
    state=read_current(tmp_path/'shared');field=state['snapshot']['fields']['energy/inverter/ac_power/output_terminal']
    assert state['published_at']==now[0].isoformat()
    assert field['value'] is None and field['reason']=='expired_source'
    assert field['valid_until']==(NOW+timedelta(seconds=25)).isoformat()
