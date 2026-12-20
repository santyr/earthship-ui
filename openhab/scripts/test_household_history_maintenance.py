"""One preselected empty successor, never automatic expansion or recycling."""

import pytest

from household import state_history_catalog as catalog
from household.state_history import HistoryStore, install_history_capacity
from household_history_transition import predecessor
from household_state_audit import history_write_capacity
from test_household_history_transition import full, guard, event


@pytest.fixture
def scenario(full, tmp_path):
    root, settings, state, marks = full
    settings['history_catalog']['max_segments'] = 4
    profile = dict(schema='earthship-household-history-capacity/v1', max_index_bytes=2**25,
                   max_original_bytes=2**25, max_originals=32768)
    for name in ('2', 'next'):
        store = HistoryStore(tmp_path/name)
        install_history_capacity(store.directory, profile, expected=store.references(), guard=guard)
    proof = predecessor(settings, state, guard=guard, rollover=True)
    budget = history_write_capacity(root, max_segments=4, guard=guard)
    journal = tmp_path/'journal'
    journal.mkdir(mode=0o700)
    return dict(root=root, successor=tmp_path/'next', journal=journal,
                expected=proof['catalog_sha256'], budget=budget, verify=lambda: proof, guard=guard)


def test_below_threshold_never_reaches_switch(scenario):
    import household_history_maintenance as m
    scenario['verify'] = lambda: pytest.fail('unnecessary full proof')
    assert m.maintain(**scenario, apply=True)['status'] == 'headroom'
    assert not list(scenario['journal'].iterdir())


@pytest.mark.parametrize('remaining', [3072, 3073])
def test_record_boundary(scenario, remaining):
    import household_history_maintenance as m
    a = scenario['budget']['active']
    a['remaining_records'] = remaining
    assert m.due(a) == (remaining == 3072)


def test_replay_and_one_shot_after_reversal(scenario, monkeypatch):
    import household_history_maintenance as m
    monkeypatch.setattr(m, 'due', lambda _: True)
    plan = m.maintain(**scenario, apply=False)
    assert plan['status'] == 'ready' and not list(scenario['journal'].iterdir())
    assert catalog._read_head(scenario['root']) == scenario['expected']
    result = m.maintain(**scenario, apply=True)
    assert result['status'] == 'selected' and result['target'] == plan['target']
    assert catalog.reverse_empty_history_catalog(scenario['root'], expected=result['target'],
                                                 max_segments=4, guard=guard) == scenario['expected']
    with pytest.raises(ValueError, match='journal'):
        m.maintain(**scenario, apply=True)


@pytest.mark.parametrize('drift', ['profile', 'occupied', 'membership', 'pages', 'space',
                                    'checkpoint', 'late', 'owner', 'allowance', 'catalog'])
def test_refuse_changed_preconditions(scenario, monkeypatch, drift):
    import household_history_maintenance as m
    monkeypatch.setattr(m, 'due', lambda _: True)
    budget = scenario['budget']
    proof = scenario['verify']()
    original = scenario['expected']
    if drift == 'occupied':
        HistoryStore(scenario['successor']).append_fact(event(4))
    elif drift == 'profile':
        budget['active']['profile_sha256'] = 'a'*64
    elif drift == 'membership':
        proof['membership_manifest_sha256'] = 'a'*64
    elif drift == 'pages':
        budget['membership']['remaining_pages'] = 1
    elif drift == 'space':
        budget['filesystem']['free_bytes'] = budget['filesystem']['reserve_bytes']
    elif drift == 'checkpoint':
        budget['checkpoint_entries']['remaining'] = 0
    elif drift == 'late':
        HistoryStore(scenario['root'].parent/'2').append_fact(event(4))
    elif drift == 'owner':
        calls = iter((proof, dict(proof, generation=77)))
        scenario['verify'] = lambda: next(calls)
    elif drift == 'allowance':
        proof['proposed_limit'] += 1
    else:
        scenario['expected'] = 'a'*64
    with pytest.raises(ValueError):
        m.maintain(**scenario, apply=True)
    assert catalog._read_head(scenario['root']) == original


def test_crash_after_selection_preserves_intent_and_refuses_retry(scenario, monkeypatch):
    import household_history_maintenance as m
    monkeypatch.setattr(m, 'due', lambda _: True)
    switch = catalog.publish_history_catalog

    def crash(*args, **kw):
        switch(*args, **kw)
        raise RuntimeError('interrupted')

    monkeypatch.setattr(catalog, 'publish_history_catalog', crash)
    with pytest.raises(RuntimeError):
        m.maintain(**scenario, apply=True)
    assert (scenario['journal']/'intent.json').is_file()
    assert not (scenario['journal']/'verified.json').exists()
    with pytest.raises(ValueError, match='journal'):
        m.maintain(**scenario, apply=True)


@pytest.mark.parametrize('field', ['remaining_index_bytes', 'remaining_original_bytes'])
def test_byte_limit_can_precede_record_limit(scenario, field):
    from household_history_maintenance import due

    active = scenario['budget']['active']
    active[field] = 4 * 1024**2 + 1
    assert not due(active)
    active[field] -= 1
    assert due(active)


def test_stale_proof_cannot_commit_new_ledger(scenario, monkeypatch):
    import household_history_maintenance as m
    monkeypatch.setattr(m, 'due', lambda _: True)
    proof = scenario['verify']()
    calls = []

    def race():
        calls.append(None)
        if len(calls) == 2:
            HistoryStore(scenario['root'].parent/'2').append_fact(event(4))
        return proof

    scenario['verify'] = race
    with pytest.raises(ValueError, match='differs from catalog reference'):
        m.maintain(**scenario, apply=True)
    assert catalog._read_head(scenario['root']) == scenario['expected']
    assert (scenario['journal']/'intent.json').exists()
    assert not (scenario['journal']/'verified.json').exists()


def test_reader_contention_stops_selection(scenario, monkeypatch):
    import household_history_maintenance as m
    monkeypatch.setattr(m, 'due', lambda _: True)
    with catalog.open_history_catalog(scenario['root'], max_segments=4, guard=guard):
        with pytest.raises(ValueError, match='busy'):
            m.maintain(**scenario, apply=True)
    assert catalog._read_head(scenario['root']) == scenario['expected']


def test_pressure_failure_after_intent_never_autoretries(scenario, monkeypatch):
    import household_history_maintenance as m
    monkeypatch.setattr(m, 'due', lambda _: True)

    def pressure():
        if (scenario['journal']/'intent.json').exists():
            raise TimeoutError()

    scenario['guard'] = pressure
    with pytest.raises(TimeoutError):
        m.maintain(**scenario, apply=True)
    assert catalog._read_head(scenario['root']) == scenario['expected']
    scenario['guard'] = guard
    with pytest.raises(ValueError, match='journal'):
        m.maintain(**scenario, apply=True)


def test_detect_missing_empty_slot_before_due(scenario):
    import household_history_maintenance as m
    scenario['successor'] = scenario['root'].parent/'not-prepared'
    with pytest.raises((ValueError, FileNotFoundError)):
        m.maintain(**scenario, apply=True)
    assert not scenario['successor'].exists()
    assert catalog._read_head(scenario['root']) == scenario['expected']
