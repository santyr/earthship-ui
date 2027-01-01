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


def projection(paths, head, ledger, **kwargs):
    from household.operator_receipts import read_responses
    options = dict(as_of=LATE, known_at=LATE, expected=head, guard=guard,
                   history=ledger.references(), max_segments=3)
    options.update(kwargs)
    return read_responses(paths[1], ledger.directory, **options)


def populate(paths, tmp_path, *rows):
    ledger = HistoryStore(tmp_path/"read-source")
    write(paths[0], *rows)
    head = take(paths, FIRST)
    root = tmp_path/"catalog"
    root.mkdir(mode=0o700)
    opts = dict(max_segments=3, guard=guard)
    catalogs.publish_history_catalog(root, active=ledger.directory, expected=None,
                                     previous_history=None, **opts)
    with catalogs.catalog_history_writer(root, **opts) as writer:
        replay(paths[1], expected=head, writer=writer, guard=guard)
    return head, ledger


def test_response_cutoffs_and_evidence(paths, tmp_path):
    head, ledger = populate(paths, tmp_path, ROW)
    assert projection(paths, head, ledger, known_at=AT) == ()
    response, = projection(paths, head, ledger, known_at=FIRST)
    assert response['kind'] == 'report_action_taken'
    assert response['physical_outcome'] == 'unknown'
    assert response['available_at'] == FIRST and response['event_at'] == AT
    assert response['report_id'] == ROW['report_id']
    assert response['evidence_class'] == 'operator_report'


def test_expiry_does_not_erase_response(paths, tmp_path):
    snooze = dict(ROW, kind='snooze', snooze_until=SECOND)
    dismiss = dict(ROW, kind='dismiss', event_id='third')
    head, ledger = populate(paths, tmp_path, snooze, dismiss)
    early = projection(paths, head, ledger, as_of=FIRST)
    late = projection(paths, head, ledger, as_of=SECOND)
    assert [e['kind'] for e in early] == ['snooze', 'dismiss']
    assert early[0]['snooze_active'] and not late[0]['snooze_active']
    assert early[0]['snooze_until'] == SECOND
    assert not early[1]['snooze_active']


def test_unverified_or_partial_history_refused(paths, tmp_path):
    head, ledger = populate(paths, tmp_path, ROW)
    old = ledger.references()
    write(paths[0], ROW, UNDO)
    new = take(paths, SECOND, head)
    assert projection(paths, new, ledger, known_at=FIRST)
    for pin in (head, None, new):
        with pytest.raises(ValueError):
            projection(paths, pin, ledger)
    with pytest.raises(ValueError):
        projection(paths, new, ledger, history=None)
    assert ledger.references() == old


def test_checkpoint_undo_across_rollover(paths, tmp_path):
    from household.operator_receipts import read_responses
    old, active = HistoryStore(tmp_path/'older'), HistoryStore(tmp_path/'newer')
    root = tmp_path/'catalog'
    root.mkdir(mode=0o700)
    opts = dict(max_segments=3, guard=guard)
    first = catalogs.publish_history_catalog(root, active=old.directory, expected=None,
                                              previous_history=None, **opts)
    write(paths[0], ROW)
    one = take(paths, FIRST)
    with catalogs.catalog_history_writer(root, **opts) as writer:
        eid, = replay(paths[1], expected=one, writer=writer, guard=guard)
    catalogs.publish_history_catalog(root, active=active.directory, expected=first,
                                     previous_history=old.references(), **opts)
    write(paths[0], ROW, UNDO)
    two = take(paths, SECOND, one)
    with catalogs.catalog_history_writer(root, **opts) as writer:
        before = writer.references()
        replay(paths[1], expected=two, writer=writer, guard=guard)
        after = writer.references()
    def read(as_of=LATE, known_at=LATE, history=after):
        return read_responses(paths[1], root, expected=two, history=history,
                              segmented=True, as_of=as_of, known_at=known_at, **opts)
    assert read(known_at=FIRST)[0]['event_id'] == eid
    assert read(as_of=AT)[0]['event_id'] == eid
    assert read(known_at=SECOND) == ()
    assert read(known_at=FIRST, history=before) == read(known_at=FIRST)
    with pytest.raises(ValueError):
        read(history=before)


def test_only_corrected_response_removed_even_at_same_instant(paths, tmp_path):
    other = dict(ROW, event_id='separate', kind='acknowledge')
    head, ledger = populate(paths, tmp_path, ROW, other, dict(UNDO, at=AT))
    response, = projection(paths, head, ledger)
    assert response['kind'] == 'acknowledge'
    assert response['physical_outcome'] == 'unknown'
    assert len(ledger.read_as_known(keys=['human_advice'], as_of=LATE, known_at=LATE)) == 3


def test_equal_counts_do_not_hide_wrong_journal(paths, tmp_path):
    _, ledger = populate(paths, tmp_path, ROW)
    other = tmp_path/'elsewhere'
    other.mkdir(mode=0o700)
    write(paths[0], dict(ROW, kind='dismiss'))
    selected = (paths[0], other)
    head = take(selected, FIRST)
    with pytest.raises(ValueError, match='differs from visible receipts'):
        projection(selected, head, ledger)


def test_snooze_entered_before_capture_expires_before_becoming_known(paths, tmp_path):
    row = dict(ROW, kind='snooze', snooze_until=FIRST)
    head, ledger = populate(paths, tmp_path, row)
    assert projection(paths, head, ledger, as_of=AT, known_at=AT) == ()
    response, = projection(paths, head, ledger, as_of=FIRST, known_at=FIRST)
    assert not response['snooze_active']


@pytest.fixture
def recommendation():
    from pathlib import Path
    from household.codec import loads

    fixture = Path(__file__).resolve().parents[2]/'tests/fixtures/household-advice-v1.json'
    report = loads(fixture.read_bytes())
    rec, = report['recommendations']
    entry = dict(ROW, report_id=report['report_id'], recommendation_id=rec['recommendation_id'],
                 episode_id=rec['episode_id'], at=rec['decision_at'])
    return report, entry


def linked(paths, head, ledger, report, *, known_at=FIRST, as_of=LATE):
    from household.operator_receipts import read_report_responses

    return read_report_responses(report, paths[1], ledger.directory, expected=head,
                                 history=ledger.references(), guard=guard, as_of=as_of,
                                 known_at=known_at, max_segments=3)


def test_exact_offer_only_and_no_physical_credit(paths, tmp_path, recommendation):
    report, entry = recommendation
    renewed = dict(entry, report_id='d'*64, event_id='renewed')
    head, ledger = populate(paths, tmp_path, entry, renewed)
    # These operator records become known much later than the short offer.
    assert linked(paths, head, ledger, report, known_at=AT) == ()
    assert len(projection(paths, head, ledger)) == 2
    result, = linked(paths, head, ledger, report)
    assert result['kind'] == 'report_action_taken'
    assert result['report_id'] == report['report_id']
    assert result['evidence_class'] == 'operator_report'
    assert result['physical_outcome'] == 'unknown'
    assert result['event_at'] == entry['at']
    assert result['available_at'] == FIRST


@pytest.mark.parametrize('field', ['recommendation_id', 'episode_id'])
def test_matching_report_requires_both_identifiers(paths, tmp_path, recommendation, field):
    report, entry = recommendation
    head, ledger = populate(paths, tmp_path, dict(entry, **{field: 'a'*64}))
    with pytest.raises(ValueError, match='original recommendation'):
        linked(paths, head, ledger, report)


@pytest.mark.parametrize('early', [False, True])
def test_entry_requires_unexpired_advice(paths, tmp_path, recommendation, early):
    report, entry = recommendation
    at = '2026-09-29T23:33:22Z' if early else report['recommendations'][0]['valid_until']
    head, ledger = populate(paths, tmp_path, dict(entry, at=at))
    with pytest.raises(ValueError, match='outside original recommendation validity'):
        linked(paths, head, ledger, report)


def test_no_inference_across_reports_or_cutoffs(paths, tmp_path, recommendation):
    report, entry = recommendation
    head, ledger = populate(paths, tmp_path, dict(entry, report_id='e'*64))
    assert linked(paths, head, ledger, report) == ()
    for field in ('as_of', 'known_at'):
        with pytest.raises(ValueError, match='after review cutoff'):
            linked(paths, head, ledger, report, **{field: '2026-09-29T23:33:22Z'})
    with pytest.raises(ValueError, match='report identity differs'):
        linked(paths, head, ledger, dict(report, report_id='e'*64))
    with pytest.raises(ValueError, match='human-only advice'):
        linked(paths, head, ledger, dict(report, automatic_actuation=True))


def test_numerical_reencoding_never_repairs_an_original(paths, tmp_path, recommendation):
    report, entry = recommendation
    head, ledger = populate(paths, tmp_path, entry)
    baseline = report['recommendations'][0]['baseline']
    assert type(baseline['state']) is float and baseline['state'] == 0.0
    baseline['state'] = 0
    with pytest.raises(ValueError, match='recommendation identity differs'):
        linked(paths, head, ledger, report)
