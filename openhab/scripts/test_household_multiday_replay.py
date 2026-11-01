"""Independent retained-source dispatch, with original pins and bounded scratch."""
from pathlib import Path
from hashlib import sha256
from datetime import timedelta
import sys
import pytest
from household.codec import loads
from household.multiday_receipt import prepare,retain
from household.multiday_replay import replay_retained_candidate
from household.state_fields import clock
from test_household_state_horizons import case


@pytest.fixture
def original(tmp_path):
    state,source=case();at=clock(state['published_at']);receipt=prepare(state=state,load_source=source,clock=lambda:at)
    owner=tmp_path/'owner';marker=retain(receipt,store=owner,clock=lambda:at+timedelta(seconds=1),reserve=lambda _:None)
    path=owner/'forecasts'/(receipt['receipt_id']+'.multiday-retention-v2.json');scratch=tmp_path/'scratch';scratch.mkdir(mode=0o700)
    return dict(owner_store=owner,marker_path=path,marker_sha256=sha256(path.read_bytes()).hexdigest(),interpreter=sys.executable,scratch=scratch)


def test_original_sources_replay_independently_of_current_parent_module(original,monkeypatch):
    import household.multiday_receipt as current
    monkeypatch.setattr(current,'replay',lambda *a,**k:pytest.fail('current runtime used'))
    before={p:p.read_bytes() for p in original['owner_store'].rglob('*') if p.is_file()}
    result=replay_retained_candidate(**original)
    assert result['original_clocks_and_bytes_equal'] and result['scratch_cleaned']
    assert 'openhab/scripts/household/multiday_receipt.py' in result['loaded_project_modules']
    assert not result['observation_acquisition'] and not result['operational_selection_changed']
    assert list(original['scratch'].iterdir())==[]
    assert before=={p:p.read_bytes() for p in original['owner_store'].rglob('*') if p.is_file()}


@pytest.mark.parametrize('damage',['marker_pin','interpreter','source_bytes','scratch_alias','deadline'])
def test_changed_runtime_or_originals_cannot_dispatch(original,monkeypatch,tmp_path,damage):
    import household.multiday_replay as dispatcher
    monkeypatch.setattr(dispatcher.subprocess,'run',lambda *a,**k:pytest.fail('invalid request reached child'))
    if damage=='marker_pin':original['marker_sha256']='f'*64
    elif damage=='interpreter':
        path=tmp_path/'wrong-python';path.write_bytes(b'wrong');path.chmod(0o700);original['interpreter']=path
    elif damage=='source_bytes':
        marker=loads(original['marker_path'].read_bytes());path=Path(marker['runtime_source_path']);path.write_bytes(path.read_bytes()+b' ')
    elif damage=='scratch_alias':
        alias=tmp_path/'alias';alias.symlink_to(original['scratch']);original['scratch']=alias
    else:original['timeout_seconds']=21
    with pytest.raises((ValueError,OSError)):replay_retained_candidate(**original)


@pytest.mark.parametrize('failure',['timeout','exit'])
def test_child_failure_cleans_only_its_disposable_scratch(original,monkeypatch,failure):
    from types import SimpleNamespace
    import household.multiday_replay as dispatcher
    before={p:p.read_bytes() for p in original['owner_store'].rglob('*') if p.is_file()}
    def run(*a,**k):
        if failure=='timeout':raise dispatcher.subprocess.TimeoutExpired(a[0],k['timeout'])
        return SimpleNamespace(returncode=1)
    monkeypatch.setattr(dispatcher.subprocess,'run',run)
    with pytest.raises(ValueError):replay_retained_candidate(**original)
    assert list(original['scratch'].iterdir())==[]
    assert before=={p:p.read_bytes() for p in original['owner_store'].rglob('*') if p.is_file()}


def test_resealed_derived_prediction_fails_real_historical_numerical_replay(original):
    from household.codec import canonical,identity
    marker=loads(original['marker_path'].read_bytes());receipt=loads(Path(marker['receipt_path']).read_bytes())
    candidate=receipt['candidate'];candidate['storage']['trajectory'][-1]['nominal_soc_pct']-=1.
    candidate['candidate_id']=identity({k:v for k,v in candidate.items() if k!='candidate_id'})
    receipt['receipt_id']=identity({k:v for k,v in receipt.items() if k!='receipt_id'});raw=canonical(receipt)
    path=original['owner_store']/'forecasts'/(sha256(raw).hexdigest()+'.multiday-energy-v1.json');path.write_bytes(raw);path.chmod(0o600)
    marker.update(receipt_id=receipt['receipt_id'],candidate_id=candidate['candidate_id'],receipt_path=str(path),receipt_bytes_sha256=sha256(raw).hexdigest())
    marker['retention_id']=identity({k:v for k,v in marker.items() if k!='retention_id'});raw=canonical(marker)
    path=original['owner_store']/'forecasts'/(receipt['receipt_id']+'.multiday-retention-v2.json');path.write_bytes(raw);path.chmod(0o600)
    original.update(marker_path=path,marker_sha256=sha256(raw).hexdigest())
    with pytest.raises(ValueError,match='numerical replay failed'):replay_retained_candidate(**original)
    assert list(original['scratch'].iterdir())==[]
