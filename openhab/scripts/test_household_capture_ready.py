"""Durable input dispatch, using synthetic original inputs and real files/locks."""
from datetime import timedelta
import pytest
from test_household_forecast_opportunity_storage import captured
from household.forecast_opportunity import transition,read_head


def dispatch(c,**extra):
    return dict(store=c.store,document=c.document,clock_now=c.args['clock_now'],
        guard=lambda:None,maximum_store_bytes=16*1024**2,**extra)


def test_ready_requires_complete_preissue_checkpoint_not_just_raw_handoff(tmp_path,monkeypatch):
    from household.forecast_opportunity import mark_capture_ready,read_capture_ready
    c,args=captured(tmp_path,monkeypatch)
    with pytest.raises(ValueError,match='captured opportunity'):mark_capture_ready(**dispatch(c))
    assert read_capture_ready(c.store) is None
    pin,_=transition(**args)
    result=mark_capture_ready(**dispatch(c))
    assert result['checkpoint_sha256']==pin
    ready=read_capture_ready(c.store)
    assert ready[0]==pin and ready[1]['phase']=='captured' and ready[2].content==args['frozen'].content


def test_phase_progress_and_dispatch_retry_do_not_retrigger_capture(tmp_path,monkeypatch):
    from household.forecast_opportunity import mark_capture_ready,read_capture_ready,READY
    c,args=captured(tmp_path,monkeypatch);pin,_=transition(**args)
    mark_capture_ready(**dispatch(c));path=c.store/READY
    def signature():
        s=path.stat();return s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
    original_signature=signature();raw=path.read_bytes()
    c.now[0]=c.origin+timedelta(seconds=1)
    transition(**(args|dict(phase='preparing',physical_state_id='a'*64)))
    assert read_head(c.store)[1]['phase']=='preparing'
    mark_capture_ready(**dispatch(c))
    assert path.read_bytes()==raw and signature()==original_signature
    assert read_capture_ready(c.store)[0]==pin


@pytest.mark.parametrize('refusal',['expired','guard','quota','missing_original'])
def test_refused_dispatch_never_exposes_ready_pointer(tmp_path,monkeypatch,refusal):
    from household.forecast_opportunity import mark_capture_ready,read_capture_ready
    c,args=captured(tmp_path,monkeypatch);transition(**args);kw=dispatch(c)
    if refusal=='expired':c.now[0]=c.origin+timedelta(seconds=85)
    elif refusal=='guard':
        def fail():raise TimeoutError('original dispatch guard')
        kw['guard']=fail
    elif refusal=='quota':kw['maximum_store_bytes']=1
    else:(c.store/'weather-blobs'/(args['reference']['blob_sha256']+'.json')).unlink()
    with pytest.raises((ValueError,OSError,TimeoutError)):mark_capture_ready(**kw)
    assert read_capture_ready(c.store) is None


def test_ready_is_in_common_quota_and_archive_dependency_graph(tmp_path,monkeypatch):
    from household.forecast_opportunity import mark_capture_ready,READY
    from household.weather_originals import archive_inventory
    from household.state_publication import assemble_household_state,publish_household_state
    from household.state_archive_catalog import capture
    c,args=captured(tmp_path,monkeypatch);pin,_=transition(**args);mark_capture_ready(**dispatch(c))
    assert c.store/READY in dict(archive_inventory(c.store))
    state=assemble_household_state(snapshot=args['frozen'].to_dict()['input_snapshot'],forecast=None,advisories=None,
        history={},applicability={},previous_state=None,now=c.now[0].isoformat())
    publish_household_state(state,store=c.store,expected_current_id=None,guard=lambda:None)
    rows={r['path']:r for r in capture(c.store)['objects']}
    assert rows[READY]['required_paths']==['weather-blobs/'+pin+'.json']


def test_numerical_common_mode_cannot_reacquire_uncheckpointed_inputs(tmp_path,monkeypatch):
    from household.source_handoff_worker import ForecastIntakePreparation
    from household.forecast_graph import ForecastOpportunity
    import household.source_handoff_worker as worker
    c,args=captured(tmp_path,monkeypatch)
    session=ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None),
        clock_now=c.args['clock_now'],require_captured=True)
    monkeypatch.setattr(worker,'capture_selected_inputs',lambda *a,**kw:pytest.fail('numerical invocation reacquired inputs'))
    with pytest.raises(ValueError,match='reacquisition refused'):
        session.capture(c.item,store=c.store)


def test_trigger_template_watches_only_capture_ready_not_numerical_phase_heads():
    from pathlib import Path
    raw=(Path(__file__).resolve().parents[2]/'deploy/household-calibrated-energy.path.d/common-capture.conf').read_text()
    paths=[s for s in raw.splitlines() if s.startswith(('PathChanged=','PathExists='))]
    assert paths==['PathChanged=','PathExists=','PathExists=%h/.local/state/household-intel/shared-state/forecast-capture-ready.json']


def test_acknowledgement_removes_only_signal_and_preserves_all_immutable_inputs(tmp_path,monkeypatch):
    from household.forecast_opportunity import mark_capture_ready,acknowledge_capture_ready,read_capture_ready
    c,args=captured(tmp_path,monkeypatch);pin,_=transition(**args);mark_capture_ready(**dispatch(c))
    originals={p:p.read_bytes() for p in (c.store/'weather-blobs').iterdir()};head=read_head(c.store)
    assert acknowledge_capture_ready(store=c.store,checkpoint_sha256='f'*64,guard=lambda:None)['status']=='newer_capture_preserved'
    assert read_capture_ready(c.store)[0]==pin
    assert acknowledge_capture_ready(store=c.store,checkpoint_sha256=pin,guard=lambda:None)['status']=='acknowledged'
    assert read_capture_ready(c.store) is None and read_head(c.store)==head
    assert all(p.read_bytes()==raw for p,raw in originals.items())
    assert acknowledge_capture_ready(store=c.store,checkpoint_sha256=pin,guard=lambda:None)['status']=='already_acknowledged'


def test_acknowledgement_refusal_keeps_pending_signal(tmp_path,monkeypatch):
    from household.forecast_opportunity import mark_capture_ready,acknowledge_capture_ready,read_capture_ready
    c,args=captured(tmp_path,monkeypatch);pin,_=transition(**args);mark_capture_ready(**dispatch(c))
    def refused():raise TimeoutError('original acknowledgement guard')
    with pytest.raises(TimeoutError):acknowledge_capture_ready(store=c.store,checkpoint_sha256=pin,guard=refused)
    assert read_capture_ready(c.store)[0]==pin


def test_signal_changed_inside_final_guard_is_not_removed(tmp_path,monkeypatch):
    from household.forecast_opportunity import mark_capture_ready,acknowledge_capture_ready,READY
    c,args=captured(tmp_path,monkeypatch);pin,_=transition(**args);mark_capture_ready(**dispatch(c))
    from household import forecast_opportunity
    path=c.store/READY
    read_pointer=forecast_opportunity._read_pointer
    observed=[]
    def track_pointer(root,name):
        result=read_pointer(root,name)
        if name==READY:observed.append(result)
        return result
    monkeypatch.setattr(forecast_opportunity,'_read_pointer',track_pointer)
    def mutate():
        if observed:
            observed.clear()
            path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='signal changed'):
        acknowledge_capture_ready(store=c.store,checkpoint_sha256=pin,guard=mutate)
    assert path.exists() and path.read_bytes().endswith(b' ')
