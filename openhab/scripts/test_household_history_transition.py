"""Rehearse the three-to-four segment boundary without a production writer."""

import pytest

from household import state_history_catalog as history
from household.state_history import HistoryStore
from household.state_history_retention import capture_history_retention
from household_history_transition import predecessor
from test_household_state_history import fact


def guard():
    pass


def event(i):
    return fact(at=f'2026-10-31T10:0{i}:00+00:00')


@pytest.fixture
def full(tmp_path):
    return full_catalog(tmp_path, 3)


def full_catalog(tmp_path, count):
    root = tmp_path/'catalog'
    root.mkdir(mode=0o700)
    pin = refs = None
    marks = []
    opts = dict(max_segments=count, guard=guard)
    for i in range(count):
        store = HistoryStore(tmp_path/str(i))
        pin = history.publish_history_catalog(root, active=store.directory, expected=pin,
                                              previous_history=refs, **opts)
        with history.catalog_history_writer(root, **opts) as writer:
            writer.append_facts([event(i)], guard=guard)
            published = writer.references()
            if i:
                marks.append(published['event_watermark'])
        refs = store.references()
    settings = dict(history_catalog=dict(path=str(root), max_segments=count, legacy_ledger=str(tmp_path/'0')))
    state = dict(component_status=dict(history_checkpoint=dict(available=True, reason=None)),
                 history=dict(published, outcome_count=7, outcome_watermark='b'*64))
    return root, settings, state, marks


def test_replay_and_empty_reversal(full, tmp_path):
    root, settings, state, marks = full
    proof = predecessor(settings, state, guard=guard)
    assert proof['event_count'] == 3 and proof['active_history']['event_count'] == 1
    opts = dict(max_segments=proof['proposed_limit'], guard=guard)
    fourth = HistoryStore(tmp_path/'3')
    args = dict(active=fourth.directory, expected=proof['catalog_sha256'],
                previous_history=proof['active_history'], guard=guard)
    with pytest.raises(ValueError, match='bounded'):
        history.publish_history_catalog(root, max_segments=3, **args)
    pin = history.publish_history_catalog(root, max_segments=4, **args)
    for _ in range(2):
        assert history.reverse_empty_history_catalog(root, expected=pin, **opts) == proof['catalog_sha256']
    assert predecessor(settings, state, guard=guard) == proof
    assert history.publish_history_catalog(root, max_segments=4, **args) == pin
    with history.catalog_history_writer(root, **opts) as writer:
        # A checkpoint alone, even over an empty fourth ledger, closes reversal.
        empty = writer.references()
    with pytest.raises(ValueError, match='checkpoint evidence'):
        history.reverse_empty_history_catalog(root, expected=pin, **opts)
    with history.catalog_history_writer(root, **opts) as writer:
        writer.append_facts([event(1), event(3)], guard=guard)
        latest = writer.references()
    assert latest['event_count'] == 4
    marks.extend([empty['event_watermark'], latest['event_watermark']])
    for watermark, expected in zip(marks, [2, 3, 3, 4], strict=True):
        rows = history.read_history_checkpoint_as_known(
            root, watermark, keys=[event(0)['key']], as_of=event(4)['event_at'],
            known_at=event(4)['available_at'], **opts)
        assert rows == [event(i) for i in range(expected)]
    proof = capture_history_retention(root, watermarks=set(marks), **opts)
    assert len(proof['ledger_directories']) == len(proof['generations']) == 4
    assert not proof['collection_authorized']
    with pytest.raises(ValueError, match='not empty'):
        history.reverse_empty_history_catalog(root, expected=pin, **opts)


@pytest.mark.parametrize('case', ['ancestor', 'count', 'legacy', 'unfilled', 'late', 'status', 'fence'])
def test_refuses_drift(full, case):
    root, settings, state, marks = full
    proof = predecessor(settings, state, guard=guard)
    if case == 'ancestor':
        state['history']['event_watermark'] = marks[0]
    elif case == 'count':
        state['history']['event_count'] += 1
    elif case == 'legacy':
        settings['history_catalog']['legacy_ledger'] = str(root)
    elif case == 'unfilled':
        settings['history_catalog']['max_segments'] = 4
    elif case == 'late':
        HistoryStore(root.parent/'2').append_fact(event(3))
    elif case == 'status':
        state['component_status'].clear()
    elif case == 'fence':
        (root/'checkpoint-generations'/(proof['catalog_sha256']+'.json')).unlink()
    with pytest.raises(ValueError):
        predecessor(settings, state, guard=guard)


def test_pinned_packed_predecessor_still_replays_after_fourth_append(full, tmp_path):
    from household import state_history_membership_rollover as rollover
    from household.state_history_membership_pack import HistoryMembershipPack, write_membership_archive

    root, settings, state, marks = full
    path, journal = tmp_path/'archive', tmp_path/'journal'
    journal.mkdir(mode=0o700)
    result = write_membership_archive(root, output=path, guard=guard)
    pin = result['manifest_sha256']
    archive = HistoryMembershipPack(path, catalog=root, manifest_sha256=pin)
    intent = rollover.prepare(root, journal, archive, verify_owner=guard, guard=guard)
    rollover.activate(root, journal, archive, intent_sha256=intent, verify_owner=guard, guard=guard)
    assert not list((root/'membership').iterdir())
    with pytest.raises(FileNotFoundError):
        predecessor(settings, state, guard=guard)
    settings['history_membership_archive'] = dict(directory=str(path), sha256=pin)
    proof = predecessor(settings, state, guard=guard)
    assert proof['membership_manifest_sha256'] == pin
    opts = dict(max_segments=4, guard=guard)
    fourth = HistoryStore(tmp_path/'fourth')
    history.publish_history_catalog(root, active=fourth.directory, expected=proof['catalog_sha256'],
                                    previous_history=proof['active_history'], **opts)
    with history.catalog_history_writer(root, membership_pack=archive, **opts) as writer:
        writer.append_facts([event(3)], guard=guard)
        marks.append(writer.references()['event_watermark'])
    for count, watermark in enumerate(marks, 2):
        rows = history.read_history_checkpoint_as_known(
            root, watermark, keys=[event(0)['key']], as_of=event(4)['event_at'],
            known_at=event(4)['available_at'], membership_pack=archive, **opts)
        assert rows == [event(i) for i in range(count)]
    retained = capture_history_retention(root, watermarks=set(marks), membership_pack=archive, **opts)
    assert len(retained['checkpoint_generations']) == 3
    assert len(retained['ledger_directories']) == 4


def test_writer_cannot_advance_during_verification(full):
    root, settings, state, _ = full
    active = HistoryStore(root.parent/'2')
    with active._lock(exclusive=True):
        with pytest.raises(ValueError, match='busy'):
            predecessor(settings, state, guard=guard)
    assert predecessor(settings, state, guard=guard)['event_count'] == 3


@pytest.mark.parametrize('changed', ['confirmation', 'current', 'config', None])
@pytest.mark.parametrize('rollover', [False, True])
def test_binding_at_both_ends(full, monkeypatch, changed, rollover):
    import household_native_common_capture as capture
    from household import state_confirmation, state_publication
    from household.codec import identity
    from household_history_transition import inspect

    root, settings, state, _ = full
    if rollover:
        settings['history_catalog']['max_segments'] = 4
    settings['shared_state_store'] = str(root.parent)
    state.update(state_id='1'*64, generation_sequence=12)
    other = dict(state, state_id='2'*64)
    configs = iter([b'original', b'other' if changed == 'config' else b'original'])
    states = iter([state, other if changed == 'current' else state])
    monkeypatch.setattr(capture, 'read_config', lambda *_: (settings, next(configs)))
    monkeypatch.setattr(state_publication, 'read_current', lambda *_: next(states))
    monkeypatch.setattr(state_confirmation, 'read_confirmed_state',
                        lambda *_, **kw: (dict(confirmed_at='2026-10-31T11:00:00Z'),
                                           other if changed == 'confirmation' else state))
    if changed:
        with pytest.raises(ValueError, match='confirmed state differs|selection changed'):
            inspect('config', '3'*64, guard=guard, rollover=rollover)
    else:
        receipt = inspect('config', '3'*64, guard=guard, rollover=rollover)
        assert receipt.pop('proof_id') == identity(receipt)
        assert receipt['generation'] == 12
        assert receipt['schema'] == ('earthship-history-rollover-predecessor/v1' if rollover
                                      else 'earthship-history-predecessor/v1')
        assert receipt['previous_limit'] == (4 if rollover else 3)
        assert receipt['proposed_limit'] == 4
        assert not any(receipt[key] for key in (
            'activation_authorized', 'collection_authorized', 'automatic_actuation'))


@pytest.mark.parametrize('drift', [None, 'path', 'store', 'limit', 'skip', 'extra'])
def test_paired_capacity_preserves_both_owners(drift):
    from household_history_transition import paired_inputs

    capture = dict(history_catalog=dict(path='/catalog', max_segments=3, legacy_ledger='/original'),
                   history_membership_archive=dict(directory='/pack', sha256='d'*64))
    options = dict(history_catalog='/catalog', history_max_segments=3, history_store=None,
                   baseline_advice=True, openhab_projection=False)
    if drift:
        options.update(dict(path=dict(history_catalog='/different'), store=dict(history_store='/other'),
                            limit=dict(history_max_segments=2), extra=dict(extra=True), skip={})[drift])
        with pytest.raises(ValueError, match='matching history owners'):
            paired_inputs(capture, options, proposed_limit=5 if drift == 'skip' else 4)
        return
    candidate, observation = paired_inputs(capture, options, proposed_limit=4)
    assert candidate['history_catalog'].pop('max_segments') == 4
    assert observation.pop('history_max_segments') == 4
    assert capture['history_catalog'].pop('max_segments') == 3
    assert options.pop('history_max_segments') == 3
    assert candidate == capture and observation == options


def test_existing_spare_is_distinct_from_expansion(full, tmp_path):
    root, settings, state, marks = full
    settings['history_catalog']['max_segments'] = 4
    with pytest.raises(ValueError, match='full predecessor'):
        predecessor(settings, state, guard=guard)
    proof = predecessor(settings, state, guard=guard, rollover=True)
    assert proof['previous_limit'] == proof['proposed_limit'] == 4
    assert proof['used_segments'] == 3 and proof['unassigned_segments'] == 1
    assert proof['event_count'] == 3
    assert proof['active_history']['event_count'] == 1
    opts = dict(max_segments=4, guard=guard)
    successor = HistoryStore(tmp_path/'next')
    pin = history.publish_history_catalog(
        root, active=successor.directory, expected=proof['catalog_sha256'],
        previous_history=proof['active_history'], **opts)
    assert history.reverse_empty_history_catalog(root, expected=pin, **opts) == proof['catalog_sha256']
    assert predecessor(settings, state, guard=guard, rollover=True) == proof
    history.publish_history_catalog(root, active=successor.directory, expected=proof['catalog_sha256'],
                                    previous_history=proof['active_history'], **opts)
    with history.catalog_history_writer(root, **opts) as writer:
        writer.append_facts([event(1), event(3)], guard=guard)
        state['history'] = writer.references()
    assert state['history']['event_count'] == 4
    with pytest.raises(ValueError, match='spare'):
        predecessor(settings, state, guard=guard, rollover=True)
    with pytest.raises(ValueError, match='not empty'):
        history.reverse_empty_history_catalog(root, expected=pin, **opts)


@pytest.mark.parametrize('case', ['full', 'legacy', 'changed', 'stale', 'ledger'])
def test_spare_predecessor_refuses_drift(full, case):
    root, settings, state, marks = full
    if case != 'full':
        settings['history_catalog']['max_segments'] = 4
    if case == 'legacy':
        settings['history_catalog']['legacy_ledger'] = str(root)
    if case == 'changed':
        state['history']['event_count'] += 1
    if case == 'stale':
        state['history']['event_watermark'] = marks[0]
    if case == 'ledger':
        HistoryStore(root.parent/'2').append_fact(event(3))
    with pytest.raises(ValueError):
        predecessor(settings, state, guard=guard, rollover=True)
