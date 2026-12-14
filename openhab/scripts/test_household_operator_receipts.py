"""Offline first-receipt recovery with the actual history catalog writer."""
import json
import pytest

from household import state_history_catalog as catalogs
from household.operator_receipts import capture, replay, audit
from household.state_history import HistoryStore


AT = '2026-12-01T08:00:00Z'
FIRST = '2026-12-01T08:06:00Z'
SECOND = '2026-12-01T08:11:00Z'
LATE = '2026-12-01T09:00:00Z'
ROW = dict(origin='operator', kind='report_action_taken', at=AT, event_id='first',
           report_id='a'*64, recommendation_id='b'*64, episode_id='c'*64,
           snooze_until=None, corrects=None)
UNDO = dict(ROW, event_id='second', kind='undo', at=FIRST, corrects='first')


def guard():
    pass


@pytest.fixture
def paths(tmp_path):
    root = tmp_path/'owner'
    receipts = tmp_path/'receipts'
    for p in root, receipts:
        p.mkdir(mode=0o700)
    return root, receipts


def write(root, *rows):
    file = root/'advice-feedback.json'
    file.write_text(json.dumps(dict(schema='earthship-household-advice-feedback/v1',events=rows)))
    file.chmod(0o600)
    return file


def take(paths, at, previous=None):
    return capture(*paths, expected=previous, guard=guard, now=lambda: at)


def test_no_source_never_means_no_response(paths):
    with pytest.raises(FileNotFoundError):
        take(paths,FIRST)
    write(paths[0])
    assert take(paths,FIRST) is None
    assert not list(paths[1].glob('*.json'))


def test_two_captures_then_delayed_import(tmp_path,paths):
    root, receipts = paths
    write(root,ROW)
    one=take(paths,FIRST)
    assert one==take(paths,SECOND,one)
    original=next(receipts.glob('*.json'))
    frozen=original.read_bytes()
    write(root,ROW,UNDO)
    two=take(paths,SECOND,one)
    assert two!=one and take(paths,LATE,two)==two
    assert original.read_bytes()==frozen
    assert audit(receipts,expected=two,guard=guard)==dict(head=two,events=2,captures=2)
    with pytest.raises(ValueError):
        audit(receipts,expected=one,guard=guard)
    # Import can run without re-reading the mutable journal.
    (root/'advice-feedback.json').unlink()
    ledger=HistoryStore(tmp_path/'ledger')
    catalog=tmp_path/'catalog'
    catalog.mkdir(mode=0o700)
    options=dict(max_segments=3,guard=guard)
    catalogs.publish_history_catalog(catalog,active=ledger.directory,expected=None,
                                     previous_history=None,**options)
    with catalogs.catalog_history_writer(catalog,**options) as writer:
        ids=replay(receipts,expected=two,writer=writer,guard=guard)
        assert replay(receipts,expected=two,writer=writer,guard=guard)==ids
    def rows(known):
        return ledger.read_as_known(keys=['human_advice'],as_of=LATE,known_at=known)
    assert rows(AT)==[]
    assert [r['event_id'] for r in rows(FIRST)]==list(ids[:1])
    old,new=rows(LATE)
    assert old['available_at']==FIRST and new['available_at']==SECOND
    assert new['supersedes_event_id']==old['event_id']
    assert old['confirmed_value'] is new['confirmed_value'] is None


@pytest.mark.parametrize('rows',[
    (), (dict(ROW,kind='dismiss'),), (UNDO,ROW), (ROW,ROW),
    (ROW,dict(UNDO,origin='device_observation')), (ROW,dict(UNDO,corrects='other'))])
def test_changed_or_invalid_prefix_never_published(paths,rows):
    write(paths[0],ROW)
    first=take(paths,FIRST)
    write(paths[0],*rows)
    with pytest.raises(ValueError):
        take(paths,SECOND,first)
    assert audit(paths[1],expected=first,guard=guard)['events']==1


def test_crash_after_capture_preserves_clock_and_requires_explicit_head(paths):
    write(paths[0],ROW)
    first=take(paths,FIRST)
    with pytest.raises(ValueError):
        take(paths,LATE)
    assert audit(paths[1],expected=first,guard=guard)['head']==first
    write(paths[0],ROW,UNDO)
    second=take(paths,SECOND,first)
    next(paths[1].glob('001-*.json')).unlink()
    with pytest.raises(ValueError):
        audit(paths[1],expected=second,guard=guard)


def test_private_and_byte_limits(paths):
    source=write(paths[0],ROW)
    source.chmod(0o644)
    with pytest.raises(ValueError):
        take(paths,FIRST)
    source.chmod(0o600)
    source.write_bytes(b' '*262145)
    with pytest.raises(ValueError):
        take(paths,FIRST)
    write(paths[0],ROW)
    head=take(paths,FIRST)
    record=next(paths[1].glob('*.json'))
    record.write_bytes(record.read_bytes().replace(FIRST.encode(),SECOND.encode()))
    with pytest.raises(ValueError):
        audit(paths[1],expected=head,guard=guard)


def test_clock_regression_and_conflicting_capture(paths):
    write(paths[0],ROW)
    head=take(paths,SECOND)
    write(paths[0],ROW,UNDO)
    with pytest.raises(ValueError):
        take(paths,FIRST,head)
    assert take(paths,LATE,head)!=head


def test_full_owner_journal_has_no_smaller_import_limit(paths):
    rows=[dict(ROW,event_id=f'row.{i}') for i in range(128)]
    write(paths[0],*rows)
    head=take(paths,FIRST)
    assert audit(paths[1],expected=head,guard=guard)['events']==128
    write(paths[0],*rows,dict(ROW,event_id='overflow'))
    with pytest.raises(ValueError):
        take(paths,SECOND,head)


def test_prepublication_interruption_does_not_backdate(paths,monkeypatch):
    from household import operator_receipts
    write(paths[0],ROW)
    real=operator_receipts._replace

    def interrupted(path,raw,check):
        def stop():
            check()
            raise InterruptedError
        real(path,raw,stop)

    with monkeypatch.context() as patch:
        patch.setattr(operator_receipts,'_replace',interrupted)
        with pytest.raises(InterruptedError):
            take(paths,FIRST)
    assert audit(paths[1],expected=None,guard=guard)['captures']==0
    take(paths,SECOND)
    assert json.loads(next(paths[1].glob('*.json')).read_bytes())['captured_at']==SECOND


def test_original_bytes_survive_format_change(paths):
    import base64
    source=write(paths[0],ROW)
    raw=source.read_bytes()
    head=take(paths,FIRST)
    source.write_bytes(raw+b'\n')
    assert take(paths,SECOND,head)==head
    receipt=json.loads(next(paths[1].glob('*.json')).read_bytes())
    assert base64.b64decode(receipt['body'],validate=True)==raw
