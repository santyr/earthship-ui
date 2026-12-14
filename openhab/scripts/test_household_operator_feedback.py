"""Source-bound human responses and corrections in the existing action ledger."""
import pytest

from household.action_history import import_operator_feedback
from household.codec import identity
from household.state_history import HistoryStore

ENTRY='2026-12-14T01:00:00Z'
KNOWN='2026-12-14T01:01:00Z'
LATER='2026-12-14T01:02:00Z'
END='2026-12-14T01:03:00Z'


def report(**changes):
    row=dict(event_id='entry.1', at=ENTRY, episode_id='a'*64, recommendation_id='b'*64,
             report_id='c'*64, kind='report_action_taken', origin='operator',
             corrects=None, snooze_until=None)
    return dict(row, **changes)


def undo(**changes):
    return dict(report(event_id='entry.2',at=LATER,kind='undo',corrects='entry.1'),**changes)


def retain(store, row, known=KNOWN, predecessor=None):
    return import_operator_feedback(row,source_ref=identity(row),store=store,
                                    guard=lambda:None,known_at=known,predecessor=predecessor)


def events(store,at=END):
    return store.read_as_known(keys=['human_advice'],as_of=END,known_at=at)


def test_late_visibility_and_undo(tmp_path):
    s=HistoryStore(tmp_path)
    first=retain(s,report())
    assert retain(s,report())==first
    assert not events(s,ENTRY)
    event,=events(s,KNOWN)
    assert event['event_kind']=='operator_reported'
    assert event['event_at']==ENTRY and event['confirmed_value'] is None
    parent=dict(record=report(),captured_at=KNOWN)
    last=retain(s,undo(),END,parent)
    assert last==retain(s,undo(),END,parent)
    assert events(s,LATER)==[event]
    reopened=HistoryStore(tmp_path)
    old,new=events(reopened)
    assert old==event and new['supersedes_event_id']==old['event_id']
    assert new['reason_code']=='undo' and new['event_kind']=='cancelled'
    assert new['evidence_class']=='operator_report' and new['confirmed_value'] is None
    assert reopened.count()==2


@pytest.mark.parametrize('change', [
    dict(corrects='missing'), dict(episode_id='d'*64), dict(recommendation_id='e'*64),
    dict(report_id='f'*64), dict(at='2026-12-13T22:00:00Z'), dict(event_id='entry.1'),
    dict(snooze_until=END)])
def test_unmatched_correction(tmp_path,change):
    s=HistoryStore(tmp_path)
    retain(s,report())
    with pytest.raises(ValueError):
        retain(s,undo(**change),END,dict(record=report(),captured_at=KNOWN))
    assert s.count()==1


@pytest.mark.parametrize('change', [
    dict(origin='device_observation'),dict(kind='target_observed'),dict(at=LATER),
    dict(snooze_until=END),dict(kind='snooze'),dict(kind='snooze',snooze_until=ENTRY),
    dict(kind='snooze',snooze_until='2026-12-15T01:01:00Z'),dict(corrects='entry.2'),
    dict(report_id=None),dict(event_id=''),dict(confirmed_value=True)])
def test_invalid_journal_record(tmp_path,change):
    s=HistoryStore(tmp_path)
    with pytest.raises(ValueError):retain(s,report(**change))
    assert s.count()==0


def test_absent_parent_and_different_original(tmp_path):
    s=HistoryStore(tmp_path)
    parent=dict(record=report(),captured_at=KNOWN)
    with pytest.raises((ValueError,FileNotFoundError)):retain(s,undo(),END,parent)
    retain(s,report())
    with pytest.raises((ValueError,FileNotFoundError)):retain(s,undo(),END,dict(parent,captured_at=ENTRY))
    with pytest.raises(ValueError):retain(s,undo(),END)
    with pytest.raises(ValueError):retain(s,report(kind='dismiss'))
    with pytest.raises(ValueError):retain(s,report(),LATER)
    assert s.count()==1


def test_no_unlinked_undo(tmp_path):
    s=HistoryStore(tmp_path)
    for row in (undo(),report()):
        with pytest.raises(ValueError):
            import_operator_feedback(row,source_ref=identity(row),store=s,guard=lambda:None)
    assert s.count()==0


def test_original_required_on_reopen(tmp_path):
    s=HistoryStore(tmp_path)
    retain(s,report(kind='snooze',snooze_until=END))
    event,=events(s)
    assert event['event_kind']=='acknowledged' and event['reason_code']=='snooze'
    (s.action_sources/(event['source_ref']+'.json')).write_bytes(b'{}')
    with pytest.raises(ValueError):events(s)


def test_old_abbreviated_record_stays_readable(tmp_path):
    s=HistoryStore(tmp_path)
    old={k:v for k,v in report().items() if k not in ('corrects','report_id','snooze_until')}
    import_operator_feedback(old,source_ref=identity(old),store=s,guard=lambda:None)
    event,=events(s)
    assert event['mapping_epoch']=='operator_journal/v1' and event['confirmed_value'] is None


def replay(writer,rows,captures,ref=None):
    from household.action_history import import_operator_journal
    journal=dict(schema='earthship-household-advice-feedback/v1',events=rows)
    return import_operator_journal(journal,source_ref=ref or identity(journal),first_captures=captures,
        writer=writer,guard=lambda:None)


def test_journal_continuation(tmp_path):
    old=HistoryStore(tmp_path/'old')
    active=HistoryStore(tmp_path/'active')
    from household import state_history_catalog as catalog
    root=tmp_path/'catalog'
    root.mkdir(mode=0o700)
    options=dict(max_segments=3,guard=lambda:None)
    initial=catalog.publish_history_catalog(root,active=old.directory,expected=None,
        previous_history=None,**options)
    with catalog.catalog_history_writer(root,**options) as writer:
        first,=replay(writer,[report()],{'entry.1':KNOWN})
    catalog.publish_history_catalog(root,active=active.directory,expected=initial,
        previous_history=old.references(),**options)
    captures={'entry.1':KNOWN,'entry.2':END}
    with catalog.catalog_history_writer(root,**options) as writer:
        ids=replay(writer,[report(),undo()],captures)
        assert replay(writer,[report(),undo()],captures)==ids
        with pytest.raises(ValueError):
            replay(writer,[report(),undo()],{'entry.1':END,'entry.2':END})
    assert ids[0]==first and events(active)[0]['supersedes_event_id']==first
    assert old.count()==active.count()==1


@pytest.mark.parametrize('rows,clocks',[
    ([report(),undo(report_id='d'*64)],{'entry.1':KNOWN,'entry.2':END}),
    ([undo(),report()],{'entry.1':KNOWN,'entry.2':END}),
    ([report(),report()],{'entry.1':KNOWN,'entry.2':END}),
    ([report(),undo()],{'entry.1':KNOWN}),
    ([report(),undo()],{'entry.1':END,'entry.2':LATER}),
    ([report(event_id=str(i)) for i in range(129)],{str(i):KNOWN for i in range(129)})])
def test_journal_prevalidation(tmp_path,rows,clocks):
    s=HistoryStore(tmp_path)
    with pytest.raises(ValueError):replay(s,rows,clocks)
    with pytest.raises(ValueError):replay(s,[report()],{'entry.1':KNOWN},ref='0'*64)
    assert s.count()==0


def test_interrupted_journal_resume(tmp_path):
    from household import state_history_catalog as catalog
    root=tmp_path/'catalog'
    root.mkdir(mode=0o700)
    active=HistoryStore(tmp_path/'active')
    options=dict(max_segments=3,guard=lambda:None)
    catalog.publish_history_catalog(root,active=active.directory,expected=None,
        previous_history=None,**options)
    rows=[report()]+[report(event_id=str(i),kind='dismiss') for i in range(31)]+[undo()]
    captures={r['event_id']:KNOWN for r in rows}
    captures['entry.2']=END

    class StopAfterFirstBatch:
        def append_action_originals(self,actions,*,guard):
            writer.append_action_originals(actions,guard=guard)
            raise InterruptedError

    with catalog.catalog_history_writer(root,**options) as writer:
        with pytest.raises(InterruptedError):
            replay(StopAfterFirstBatch(),rows,captures)
    assert active.count()==32
    with catalog.catalog_history_writer(root,**options) as writer:
        ids=replay(writer,rows,captures)
    assert len(set(ids))==active.count()==33
    assert events(active)[-1]['supersedes_event_id']==ids[0]
