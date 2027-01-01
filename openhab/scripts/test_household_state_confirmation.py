"""Actual pointer readback custody independent of weather and human advice."""
from datetime import timedelta
from hashlib import sha256
import pytest
from household.codec import canonical,identity,loads
from household.state_fields import clock
from household.state_publication import publish_household_state,read_current
from test_household_state_publication import Publication


def test_weatherless_root_is_confirmed_only_after_actual_pointer_readback(tmp_path):
    from household.state_confirmation import read_confirmed_state
    state=Publication().state();now=clock(state['published_at'])+timedelta(seconds=2)
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,
        confirm_publication=True,clock_now=lambda:now)
    marker,original=read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)
    assert original==state and state['forecast'] is None and state['advisories'] is None
    assert marker['confirmed_at']==now.isoformat() and marker['root_published_at']==state['published_at']
    assert marker['bundle_id'] is None and marker['state_bytes_sha256']==sha256(canonical(state)).hexdigest()
    assert marker['root_readback_verified'] and marker['issued'] and marker['automatic_actuation'] is False
    from household.state_archive_catalog import capture
    catalog=capture(tmp_path);row=next(r for r in catalog['objects'] if r['path'].startswith('state-emissions/'))
    assert row['required_paths']==['objects/'+state['state_id']+'.json']


def test_confirmation_recovery_preserves_first_clock_and_current_pointer(tmp_path):
    from household.state_confirmation_writer import confirm_committed_state,read_confirmed_state
    state=Publication().state();now=clock(state['published_at'])+timedelta(seconds=3)
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None)
    a=confirm_committed_state(tmp_path,state,clock_now=lambda:now,guard=lambda:None)
    before=(tmp_path/'state-emissions'/(state['state_id']+'.json')).read_bytes()
    b=confirm_committed_state(tmp_path,state,clock_now=lambda:now+timedelta(hours=1),guard=lambda:None)
    assert a==b and read_current(tmp_path)==state
    assert before==(tmp_path/'state-emissions'/(state['state_id']+'.json')).read_bytes()
    assert read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)[0]==a


def test_uncommitted_object_or_superseded_root_cannot_be_confirmed(tmp_path):
    from household.state_confirmation_writer import confirm_committed_state
    a=Publication().state();b=Publication().state(a)
    publish_household_state(a,store=tmp_path,expected_current_id=None,guard=lambda:None)
    with pytest.raises(ValueError,match='current root'):
        confirm_committed_state(tmp_path,b,clock_now=lambda:clock(b['published_at']),guard=lambda:None)
    publish_household_state(b,store=tmp_path,expected_current_id=a['state_id'],guard=lambda:None)
    with pytest.raises(ValueError,match='current root'):
        confirm_committed_state(tmp_path,a,clock_now=lambda:clock(a['published_at']),guard=lambda:None)


def test_post_commit_confirmation_failure_does_not_erase_actual_publication(tmp_path,monkeypatch):
    import household.state_confirmation_writer as confirmation
    state=Publication().state()
    def unavailable(*a,**kw):raise OSError('synthetic confirmation disk failure')
    monkeypatch.setattr(confirmation,'confirm_committed_state',unavailable)
    assert publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,
        confirm_publication=True,clock_now=lambda:clock(state['published_at']))==state
    assert read_current(tmp_path)==state
    with pytest.raises(FileNotFoundError):confirmation.read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)


@pytest.mark.parametrize('damage',['clock','identity','state_bytes','state_object','public_mode'])
def test_changed_confirmation_or_archived_state_is_refused(tmp_path,damage):
    from household.state_confirmation import read_confirmed_state
    state=Publication().state();now=clock(state['published_at'])+timedelta(seconds=1)
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,
        confirm_publication=True,clock_now=lambda:now)
    path=tmp_path/'state-emissions'/(state['state_id']+'.json');m=loads(path.read_bytes())
    if damage=='clock':m['confirmed_at']=(clock(state['published_at'])-timedelta(seconds=1)).isoformat()
    elif damage=='identity':m['state_id']='a'*64
    elif damage=='state_bytes':m['state_bytes_sha256']='a'*64
    elif damage=='state_object':(tmp_path/'objects'/(state['state_id']+'.json')).write_bytes(b'{}')
    else:path.chmod(0o644)
    if damage not in ('state_object','public_mode'):
        m['confirmation_id']=identity({k:v for k,v in m.items() if k!='confirmation_id'});path.write_bytes(canonical(m))
    with pytest.raises((ValueError,KeyError)):read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)


def test_confirmation_quota_refusal_preserves_existing_scientific_bytes(tmp_path):
    from household.state_confirmation_writer import confirm_committed_state
    state=Publication().state();publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None)
    before={str(p):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    with pytest.raises(ValueError,match='budget'):
        confirm_committed_state(tmp_path,state,clock_now=lambda:clock(state['published_at']),guard=lambda:None,maximum_store_bytes=1)
    assert before=={str(p):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
