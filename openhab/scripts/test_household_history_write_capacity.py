"""Checkpoint, ledger and membership capacity use distinct writer budgets."""
import json
from hashlib import sha256

import pytest
from household import state_history_catalog as history
from household.state_history import HistoryStore, _ledger_lock
from household.state_storage import MAX_OBJECTS
from household_state_audit import history_write_capacity, main
from test_household_state_history import fact


@pytest.fixture
def selected(tmp_path):
    root = tmp_path / 'catalog'
    root.mkdir(mode=0o700)
    old = HistoryStore(tmp_path / 'first')
    old.append_fact(fact())
    new = HistoryStore(tmp_path / 'second')
    options = dict(max_segments=2, guard=lambda: None)
    first = history.publish_history_catalog(root, active=old.directory, expected=None,
                                            previous_history=None, **options)
    pin = history.publish_history_catalog(root, active=new.directory, expected=first,
                                          previous_history=old.references(), **options)
    with history.catalog_history_writer(root, **options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:01:00Z')], guard=options['guard'])
        writer.references()
        writer.references()
    return root, new, pin, options


def test_read_only_output_matches_actual_writer_accounting(selected, capsys):
    root, new, pin, options = selected
    def snapshot():
        return {p: (p.stat().st_mtime_ns, sha256(p.read_bytes()).digest())
                for p in root.parent.rglob('*') if p.is_file()}
    before = snapshot()
    args = ['--history-membership-catalog', str(root), '--history-membership-max-segments', '2']
    assert main(args) == 0
    legacy = json.loads(capsys.readouterr().out)
    assert legacy['schema'].endswith('membership-capacity/v2') and 'active' not in legacy
    assert main(args + ['--history-write-capacity']) == 0
    raw = capsys.readouterr().out
    value = json.loads(raw)
    assert str(root.parent) not in raw
    assert value['schema'].endswith('write-capacity/v1')
    assert value['catalog_sha256'] == pin
    assert value['membership'] == legacy['membership']
    assert value['membership_manifest_sha256'] is None
    assert value['retained_declared_records'] == 1
    assert value['total_records'] == 2
    assert value['segments'] == dict(used=2, maximum=2, unassigned=0)
    assert value['checkpoint_entries'] == dict(occupied=2, maximum=MAX_OBJECTS, remaining=MAX_OBJECTS-2)
    live = new.capacity_status(guard=options['guard'])
    active = value['active']
    assert active['remaining_records'] == live['originals']['max_count'] - 1
    assert active['remaining_index_bytes'] == live['index']['max_bytes'] - live['index']['bytes']
    assert active['remaining_original_bytes'] == live['originals']['max_bytes'] - live['originals']['bytes']
    assert active['history'] == live['history']
    assert not value['automatic_actuation']
    assert snapshot() == before


@pytest.mark.parametrize('which', ['catalog', 'checkpoints', 'active'])
def test_busy_inventory_refuses_without_mutation(selected, which):
    root, new, _, options = selected
    target = dict(catalog=root, checkpoints=root/'checkpoints', active=new.directory)[which]
    with _ledger_lock(target, exclusive=True, writable=False):
        with pytest.raises(ValueError, match='busy'):
            history_write_capacity(root, **options)
    assert history_write_capacity(root, **options)['active']['history'] == new.references()


def test_damaged_index_is_not_rebuilt(selected):
    root, new, _, options = selected
    new.binding.write_bytes(b'{}')
    with pytest.raises(ValueError):
        history_write_capacity(root, **options)
    assert new.binding.read_bytes() == b'{}'


def test_timeout_releases_leases(selected):
    root, new, _, options = selected
    def expired():
        raise TimeoutError()
    with pytest.raises(TimeoutError):
        history_write_capacity(root, max_segments=2, guard=expired)
    assert history_write_capacity(root, **options)['active']['history'] == new.references()


@pytest.mark.parametrize('args', [[], ['--confirmed-health', '/invalid'], ['--history-membership-max-segments','0']])
def test_option_requires_dedicated_valid_catalog(args):
    with pytest.raises(SystemExit):
        main(['--history-write-capacity', *args])


def test_inventory_cannot_mix_generations(selected, monkeypatch):
    root, _, _, options = selected
    actual = history.history_membership_capacity
    def changed(*args, **kwargs):
        return dict(actual(*args, **kwargs), catalog_sha256='0'*64)
    monkeypatch.setattr(history, 'history_membership_capacity', changed)
    with pytest.raises(ValueError, match='catalog changed'):
        history_write_capacity(root, **options)


def test_lock_and_extra_entries_consume_real_checkpoint_space(selected):
    root, _, _, options = selected
    (root/'checkpoints'/'.interrupted').touch(mode=0o600)
    value = history_write_capacity(root, **options)
    assert value['checkpoint_entries']['remaining'] == MAX_OBJECTS - 3
    assert (root/'checkpoints'/'.interrupted').exists()
