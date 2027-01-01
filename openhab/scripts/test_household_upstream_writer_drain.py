"""Exercise actual archive writers against real shared publication locks."""
from datetime import timedelta
from pathlib import Path
import fcntl
import os
import pytest
from household import state_storage as locks
from test_household_thermal_input_storage import case,source_context,originals,freeze,retain


def with_short_reader(root,call,monkeypatch,*,after_release=lambda:None):
    root=Path(root);root.mkdir(mode=0o700,parents=True,exist_ok=True)
    path=root/'publication.lock'
    if not path.exists():path.write_bytes(b'');path.chmod(0o600)
    held=[os.open(path,os.O_RDONLY)];fcntl.flock(held[0],fcntl.LOCK_SH|fcntl.LOCK_NB)
    pauses=[]
    def release(seconds):
        assert held[0] is not None and 0<seconds<=0.01
        pauses.append(seconds);os.close(held[0]);held[0]=None;after_release()
    monkeypatch.setattr(locks,'sleep',release)
    try:
        result=call()
        assert pauses,'writer did not encounter the real reader'
        return result
    finally:
        if held[0] is not None:os.close(held[0])


def test_thermal_input_retention_drains_reader_and_preserves_original(case,monkeypatch):
    from household.weather_originals import read_thermal_inputs
    context,root,_=case;frozen=freeze(context);raw=frozen.content
    reference=with_short_reader(root,lambda:retain(frozen,root),monkeypatch)
    assert read_thermal_inputs(root,reference).content==raw
    assert frozen.content==raw


def test_thermal_preissue_deadline_still_refuses_during_drain(case,monkeypatch):
    from household.weather_originals import retain_thermal_inputs
    from test_native_thermal_forecast import ISSUE
    context,root,_=case;frozen=freeze(context);now=[ISSUE]
    def expire():now[0]=ISSUE+timedelta(microseconds=1)
    with pytest.raises(ValueError,match='preissue thermal retention opportunity'):
        with_short_reader(root,lambda:retain_thermal_inputs(frozen,store=root,
            clock_now=lambda:now[0],guard=lambda:None),monkeypatch,after_release=expire)
    assert not list((root/'weather-blobs').iterdir())
    fd=os.open(root/'publication.lock',os.O_RDONLY)
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    finally:os.close(fd)


def test_root_confirmation_drains_reader_without_changing_root_clock(tmp_path,monkeypatch):
    from test_household_state_publication import Publication
    from household.state_publication import publish_household_state,read_current
    from household.state_confirmation_writer import confirm_committed_state,read_confirmed_state
    from household.state_fields import clock
    state=Publication().state();now=clock(state['published_at'])+timedelta(seconds=3)
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None)
    marker=with_short_reader(tmp_path,lambda:confirm_committed_state(tmp_path,state,
        clock_now=lambda:now,guard=lambda:None),monkeypatch)
    assert marker['confirmed_at']==now.isoformat()
    assert marker['root_published_at']==state['published_at']
    assert read_current(tmp_path)==state
    assert read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)==(marker,state)


@pytest.mark.parametrize('phase',['transition','ready','acknowledge'])
def test_captured_phase_and_operational_signals_drain_reader(tmp_path,monkeypatch,phase):
    from test_household_forecast_opportunity_storage import captured
    from household.forecast_opportunity import transition,mark_capture_ready,acknowledge_capture_ready,read_head
    c,args=captured(tmp_path,monkeypatch)
    if phase=='transition':
        pin,_=with_short_reader(c.store,lambda:transition(**args),monkeypatch)
        assert read_head(c.store)[0]==pin
        return
    pin,_=transition(**args)
    ready=lambda:mark_capture_ready(store=c.store,document=c.document,
        clock_now=c.args['clock_now'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    if phase=='ready':
        assert with_short_reader(c.store,ready,monkeypatch)['checkpoint_sha256']==pin
    else:
        ready();originals={p.name:p.read_bytes() for p in (c.store/'weather-blobs').iterdir()}
        result=with_short_reader(c.store,lambda:acknowledge_capture_ready(store=c.store,
            checkpoint_sha256=pin,guard=lambda:None),monkeypatch)
        assert result['status']=='acknowledged'
        assert {p.name:p.read_bytes() for p in (c.store/'weather-blobs').iterdir()}==originals
