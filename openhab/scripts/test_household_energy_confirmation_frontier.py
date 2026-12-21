"""Freeze visible confirmations before the clock; retain true future refusal."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import pytest
from household.codec import canonical,identity
from household import shared_energy_schedule as api
from household_native_training import directory,save

NOW=datetime(2026,11,14,12,30,tzinfo=timezone.utc)


def marker(root,pin,confirmed):
    value=dict(schema='earthship-confirmed-shared-state/v1',state_id=pin,bundle_id='b'*64,state_bytes_sha256='c'*64,
        root_published_at=(confirmed-timedelta(seconds=1)).isoformat(),confirmed_at=confirmed.isoformat(),root_readback_verified=True,issued=True,automatic_actuation=False)
    value['confirmation_id']=identity(value);path=root/api.BUCKET/(pin+'.json');path.write_bytes(canonical(value));path.chmod(0o600);return value


def test_arrival_after_frontier_does_not_enter_fixed_clock_but_next_pass_refuses_future(tmp_path,monkeypatch):
    shared=directory(tmp_path/'shared');directory(shared/api.BUCKET);owner=directory(tmp_path/'owner');outcomes=directory(owner/'outcomes')
    old=marker(shared,'a'*64,NOW-timedelta(minutes=1));issue=NOW.replace(minute=0,second=0,microsecond=0)
    state=dict(published_at=old['root_published_at'],forecast=dict(component_status={'forecast_original':dict(available=True,reason=None)},origin=issue.isoformat(),valid_until=(NOW+timedelta(hours=1)).isoformat()))
    monkeypatch.setattr(api,'read_confirmed_state',lambda *a,**kw:(old,state))
    row=dict(state_id='a'*64,origin_id='d'*64,cohort_id='e'*64,issued_at=issue.isoformat(),score_file_sha256=None,retry_after=(NOW+timedelta(hours=2)).isoformat())
    save(outcomes/'shared-index.json',dict(schema=api.INDEX_SCHEMA,forecast_population=api.POPULATION,sampling_policy=api.POLICY,shared_store=str(shared),origins={issue.isoformat():row}))
    def clock_now():
        assert not (shared/api.BUCKET/(('f'*64)+'.json')).exists()
        marker(shared,'f'*64,NOW+timedelta(seconds=1));return NOW
    def forbidden(**kw):pytest.fail('source query or forecast inference occurred')
    args=dict(owner_store=owner,shared_store=shared,guard=lambda:None,reserve=lambda n:None,hour_reader=forbidden,endpoint_reader=forbidden)
    result=api.run(**args,clock_now=clock_now)
    assert result['selected_state_id'] is None and result['source_queries']==0
    before=(outcomes/'shared-index.json').read_bytes()
    with pytest.raises(ValueError,match='future original confirmation supplied'):api.run(**args,clock_now=lambda:NOW)
    assert (outcomes/'shared-index.json').read_bytes()==before


def test_preexisting_future_marker_still_refuses(tmp_path):
    root=directory(tmp_path/'shared');directory(root/api.BUCKET);marker(root,'a'*64,NOW+timedelta(seconds=1))
    with pytest.raises(ValueError,match='future original confirmation supplied'):api._candidate(root,set(),NOW,lambda:None)


def test_frontier_remains_fixed_and_missing_original_is_not_silently_ignored(tmp_path):
    root=directory(tmp_path/'shared');directory(root/api.BUCKET);marker(root,'a'*64,NOW-timedelta(days=2))
    frontier=api._confirmation_frontier(root,lambda:None);marker(root,'b'*64,NOW+timedelta(seconds=1))
    assert api._candidate(root,set(),NOW,lambda:None,confirmation_frontier=frontier) is None
    frontier[0].unlink()
    with pytest.raises(FileNotFoundError):api._candidate(root,set(),NOW,lambda:None,confirmation_frontier=frontier)


def test_capture_is_bounded_and_cancellation_propagates(tmp_path,monkeypatch):
    root=directory(tmp_path/'shared');directory(root/api.BUCKET)
    class Entry:
        name='not-json';path=str(root/api.BUCKET/name)
    class Entries:
        def __enter__(self):return iter([Entry()]*(api.MAX_CONFIRMATION_ENTRIES+1))
        def __exit__(self,*args):pass
    monkeypatch.setattr(api.os,'scandir',lambda _:Entries())
    with pytest.raises(ValueError,match='bounded shared confirmation inventory'):api._confirmation_frontier(root,lambda:None)
    def cancel():raise TimeoutError('cancelled')
    with pytest.raises(TimeoutError):api._confirmation_frontier(root,cancel)


def test_scan_checks_deadline_even_between_kernel_samples():
    from household_calibrated_score import _confirmation_scan_guard

    ticks = iter((0.0, 0.049, 0.050, 0.061))
    checks = []
    scan = _confirmation_scan_guard(lambda: checks.append(True), 0.060,
                                    monotonic=lambda: next(ticks))
    scan()
    scan()
    assert len(checks) == 1
    scan()
    assert len(checks) == 2
    with pytest.raises(TimeoutError, match='deadline elapsed'):
        scan()
    assert len(checks) == 2


def test_full_guard_still_refuses_after_read_only_marker_scan(tmp_path, monkeypatch):
    root = directory(tmp_path/'shared')
    directory(root/api.BUCKET)
    marker(root, 'a'*64, NOW)
    scanned = []

    def refuse():
        raise ValueError('original publication resources unavailable')

    monkeypatch.setattr(api, 'read_confirmed_state', lambda *a, **kw:
                        pytest.fail('state opened after resource refusal'))
    with pytest.raises(ValueError, match='original publication resources'):
        api._candidate(root, set(), NOW, refuse, confirmation_frontier=api._confirmation_frontier(root, lambda: None),
                       scan_guard=lambda: scanned.append(True))
    assert scanned == [True]


def test_candidate_skips_only_fully_occupied_issue_hours(tmp_path, monkeypatch):
    root = directory(tmp_path/'shared')
    directory(root/api.BUCKET)
    confirmed = NOW.replace(hour=0, minute=5)
    issue = confirmed - timedelta(minutes=10)
    retained = marker(root, 'a'*64, confirmed)
    occupied = confirmed.replace(minute=0).isoformat()
    previous = issue.replace(minute=0).isoformat()
    reads = []

    def read(store, state_id, *, guard):
        reads.append(state_id)
        return retained, dict(published_at=retained['root_published_at'], forecast=dict(
            component_status={'forecast_original': dict(available=True, reason=None)},
            origin=issue.isoformat(), valid_until=(issue+timedelta(hours=1)).isoformat()))

    monkeypatch.setattr(api, 'read_confirmed_state', read)
    assert api._candidate(root, {previous, occupied}, confirmed, lambda: None) is None
    assert reads == []
    assert api._candidate(root, {occupied}, confirmed, lambda: None) == retained['state_id']
    assert reads == [retained['state_id']]


def test_later_confirmation_can_win_prior_hour_and_ties_use_state_id(tmp_path, monkeypatch):
    root = directory(tmp_path/'shared')
    directory(root/api.BUCKET)
    midnight = NOW.replace(hour=0, minute=0)
    prior = midnight - timedelta(minutes=3)
    first = midnight + timedelta(minutes=1)
    later = midnight + timedelta(minutes=2)
    local = timezone(timedelta(hours=-7))
    records = {}
    for letter, issue, confirmed in [('c', midnight, first), ('b', prior, later),
                                     ('a', prior, later), ('d', midnight, midnight+timedelta(hours=1))]:
        pin = letter*64
        retained = marker(root, pin, confirmed.astimezone(local))
        records[pin] = retained, dict(published_at=retained['root_published_at'], forecast=dict(
            component_status={'forecast_original': dict(available=True, reason=None)},
            origin=issue.astimezone(local).isoformat(), valid_until=(issue+timedelta(hours=2)).isoformat()))

    def read(store, state_id, *, guard):
        assert state_id != 'd'*64  # Cannot improve on the prior hour.
        return records[state_id]

    monkeypatch.setattr(api, 'read_confirmed_state', read)
    frontier = tuple(sorted(api._confirmation_frontier(root, lambda: None), reverse=True))
    assert api._candidate(root, set(), NOW, lambda: None, confirmation_frontier=frontier) == 'a'*64


def test_interrupted_entries_beyond_old_limit_do_not_hide_confirmation(tmp_path, monkeypatch):
    from itertools import chain, repeat
    root = directory(tmp_path/'shared')
    bucket = directory(root/api.BUCKET)
    marker(root, 'a'*64, NOW)
    confirmation = bucket/('a'*64+'.json')

    class Entries:
        def __enter__(self):
            with original(bucket) as entries:
                real = list(entries)
            return chain(repeat(bucket/'interrupted', 49_152), real)

        def __exit__(self, *args):
            pass

    original = api.os.scandir
    with monkeypatch.context() as patch:
        patch.setattr(api.os, 'scandir', lambda _: Entries())
        assert api._confirmation_frontier(root, lambda: None) == (confirmation,)
