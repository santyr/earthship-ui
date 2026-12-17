"""A report beside the four auxiliary stores has its own publication clock."""
import os
from pathlib import Path

import pytest

from household_native_training import save
import household_native_history as history
from test_native_active_score_history import fixture


def checked_state(tmp_path, monkeypatch, *, absent=False):
    _, refs, _, now = fixture(tmp_path, monkeypatch)
    root = tmp_path/'.local/state/household-intel'
    first = next(iter(history.STORES))
    for key in history.STORES:
        if not (absent and first == key):
            (root/key).mkdir(mode=0o700)
    proof = history.assess(refs, now=now, guard=lambda: None, state_root=root)
    return root, proof, first


def replace_report(root, name):
    tmp = root/('.pending-'+name)
    save(tmp, {'ready': True})
    os.replace(tmp, root/name)


@pytest.mark.parametrize('name', ['calibrated-energy-performance.json', 'daily-pv-performance.json'])
@pytest.mark.parametrize('absent', [False, True])
def test_unrelated_report_does_not_invalidate_original_inventory(tmp_path, monkeypatch, name, absent):
    root, proof, _ = checked_state(tmp_path, monkeypatch, absent=absent)
    save(root/name, {'ready': False})
    check = history.snapshot_guard(proof)
    replace_report(root, name)
    check()
    # Check again with one caller that uses its transaction-local inventory.
    check()
    assert str(root/name) not in proof['files']


@pytest.mark.parametrize('damage', ['added', 'replaced', 'optional', 'index', 'mode', 'parent'])
def test_same_report_update_cannot_mask_a_history_change(tmp_path, monkeypatch, damage):
    root, proof, first = checked_state(tmp_path, monkeypatch, absent=(damage == 'optional'))
    check = history.snapshot_guard(proof)
    replace_report(root, 'calibrated-energy-performance.json')
    store = root/first
    if damage == 'added':
        save(store/'future-sample.json', {})
    elif damage == 'replaced':
        store.rename(root/'moved')
        store.mkdir(mode=0o700)
    elif damage == 'optional':
        store.mkdir(mode=0o700)
    elif damage == 'index':
        save(store/'samples.json', {})
    elif damage == 'mode':
        root.chmod(0o770)
    else:
        root.rename(root.with_name('previous'))
        root.mkdir(mode=0o700)
    with pytest.raises((ValueError, OSError)):
        check()


@pytest.mark.parametrize('condition', ['membership', 'incomplete', 'file', 'new-child', 'optional-file'])
def test_only_a_complete_unenumerated_parent_gets_scoped_checks(tmp_path, monkeypatch, condition):
    root, proof, first = checked_state(tmp_path, monkeypatch)
    if condition == 'membership':
        proof['memberships'][str(root)] = sorted(p.name for p in root.iterdir())
    elif condition == 'incomplete':
        del proof['directories'][str(root/first)]
    elif condition == 'new-child':
        path = root/'new-store'
        path.mkdir(mode=0o700)
        inv = history.Inventory(lambda: None)
        inv.directory(path)
        proof['directories'].update(inv.directories)
    elif condition == 'optional-file':
        proof['absent'].append(str(root/'optional.json'))
    else:
        path = root/'direct.json'
        save(path, {})
        inv = history.Inventory(lambda: None)
        inv.read(path)
        proof['files'].update(inv.files)
    check = history.snapshot_guard(proof)
    replace_report(root, 'daily-pv-performance.json')
    with pytest.raises(ValueError, match='directory changed'):
        check()


@pytest.mark.parametrize('mutate', [False, True])
def test_handoff_recheck_follows_transactions_not_unrelated_reports(tmp_path, monkeypatch, mutate):
    from datetime import datetime
    from household.codec import canonical
    from household_dispatch_validation import historical_inventory, installation_dispatch_validation
    root, proof, first = checked_state(tmp_path, monkeypatch)
    stamp = datetime.fromisoformat(proof['assessed_at'])
    def guard():
        pass
    def read():
        return historical_inventory(proof, proof_bytes=canonical(proof), now=stamp, guard=guard)
    with installation_dispatch_validation(guard) as final_check:
        original, _ = read()
        replace_report(root, 'calibrated-energy-performance.json')
        if mutate:
            save(root/first/'samples.json', {})
            with pytest.raises(ValueError, match='directory changed|absent history'):
                read()
            with pytest.raises(ValueError, match='directory changed|absent history'):
                final_check()
        else:
            assert read()[0] == original
            final_check()
