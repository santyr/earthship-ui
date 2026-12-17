"""Fresh selection parsing/refusal; actual sd-bus parity is qualified separately."""
from copy import deepcopy
import pytest
from household.native_selection_reader import NativeSelectionReader,native_selection

ARGS=['/usr/bin/python3','worker.py','--stage','/private/selected','--deployment-sha256','a'*64]


def test_exact_selection_from_structured_arguments():
    assert native_selection([ARGS])==dict(stage='/private/selected',deployment_sha256='a'*64)


@pytest.mark.parametrize('commands',[
    [],[ARGS,ARGS],None,[None],[[]],
    [ARGS+['--stage','/other']],[ARGS+['--deployment-sha256','b'*64]],
    [ARGS[:-1]],[ARGS[:-1]+['A'*64]],
    [ARGS[:3]+['relative']+ARGS[4:]],
    [ARGS[:4]+['extra']+ARGS[4:]],
    [['x'*4097]+ARGS],[['x']*129+ARGS],
])
def test_ambiguous_incomplete_or_unbounded_selection_refuses(commands):
    with pytest.raises(ValueError):native_selection(commands)


def test_every_call_reads_fresh_selection_and_preserves_change(monkeypatch):
    reader=NativeSelectionReader();calls=[];commands=[deepcopy(ARGS)]
    def read():calls.append(1);return commands
    monkeypatch.setattr(reader,'_commands',read)
    assert reader()['stage']=='/private/selected'
    commands[0][3]='/private/replacement'
    assert reader()['stage']=='/private/replacement'
    assert len(calls)==2


def test_property_failure_latches_and_never_reuses_old_selection(monkeypatch):
    reader=NativeSelectionReader();calls=[]
    def read():
        calls.append(1)
        if len(calls)==1:return [ARGS]
        if len(calls)==2:raise ValueError('bus disconnected')
        return [ARGS]
    monkeypatch.setattr(reader,'_commands',read)
    assert reader()['deployment_sha256']=='a'*64
    for _ in range(2):
        with pytest.raises(ValueError,match='bus disconnected'):reader()
    assert len(calls)==2


def test_owner_change_latches_even_when_later_selection_would_match(monkeypatch):
    expected=native_selection([ARGS]);reader=NativeSelectionReader(expected=expected);commands=[deepcopy(ARGS)];calls=[]
    def read():calls.append(1);return commands
    monkeypatch.setattr(reader,'_commands',read)
    assert reader()==expected
    commands[0][3]='/private/other'
    with pytest.raises(ValueError,match='owner changed'):reader()
    commands[0][3]=expected['stage']
    with pytest.raises(ValueError,match='owner changed'):reader()
    assert len(calls)==2


def test_unopened_reader_and_later_attempt_refuse():
    reader=NativeSelectionReader()
    for _ in range(2):
        with pytest.raises(ValueError,match='open native selection'):reader()


def test_malformed_property_releases_reply_latches_failure_and_closes_connection():
    from ctypes import c_void_p
    from types import SimpleNamespace
    calls=[];released=[];closed=[]
    def property_read(*args):
        calls.append(1);args[6]._obj.value=42;return 0
    reader=NativeSelectionReader();reader._bus=c_void_p(7)
    reader._lib=SimpleNamespace(sd_bus_get_property=property_read,
        sd_bus_message_enter_container=lambda *a:-74,
        sd_bus_message_unref=lambda message:released.append(message.value),
        sd_bus_flush_close_unref=lambda bus:closed.append(bus.value))
    for _ in range(2):
        with pytest.raises(ValueError,match='property read refused'):reader()
    assert calls==[1] and released==[42]
    reader.__exit__(None,None,None);reader.close()
    assert closed==[7] and reader._bus.value is None


@pytest.mark.parametrize('mode',['changed','disconnected'])
def test_worker_refuses_live_selection_change_and_closes_reader(tmp_path,monkeypatch,mode):
    """Native admission/resource boundaries are synthetic; worker guard is real."""
    from types import SimpleNamespace
    import component_household_worker as worker
    import household.source_handoff_worker as consumer
    import household.native_selection_reader as selection
    import household_cycle_pressure as pressure
    selected=dict(stage=str(tmp_path/'stage'),deployment_sha256='a'*64)
    current=[dict(selected)];calls=[];closed=[]
    class Reader:
        def __init__(self,*,expected):assert expected==selected
        def __enter__(self):return self
        def __exit__(self,*args):closed.append(1)
        def __call__(self):
            calls.append(1)
            if current[0] is None:raise ValueError('bus disconnected')
            return dict(current[0])
    def consume(**args):
        args['guard']()
        current[0]=None if mode=='disconnected' else dict(selected,stage=str(tmp_path/'other'))
        args['guard']()
        pytest.fail('changed selection must stop before numerical work')
    monkeypatch.setattr(selection,'NativeSelectionReader',Reader)
    monkeypatch.setattr(worker,'effective_selection',lambda:dict(selected))
    monkeypatch.setattr(worker,'verify_stage',lambda *a,**k:None)
    monkeypatch.setattr(pressure,'PublicationHeadroom',lambda:SimpleNamespace(check=lambda:None))
    monkeypatch.setattr(consumer,'consume',consume)
    with pytest.raises(ValueError,match='disconnected' if mode=='disconnected' else 'owner changed'):
        worker.run(state=tmp_path/'state',view=tmp_path/'view',profile_path=tmp_path/'absent',profile_sha256='a'*64,
            observation_path=tmp_path/'absent-observation',publish=True,shared_state_store=tmp_path/'shared',
            shared_state_revision='e'*40,source_handoff_store=tmp_path/'source',
            shared_independent_capture=True,shared_independent_prepare=True)
    assert calls==[1,1] and closed==[1]
