"""Exercise the final publication boundary with synthetic observations only."""
import errno
from pathlib import Path

import pytest

from household import state_publication as publication
from household.state_fields import normalize_observation, restore_shared_snapshot
from test_household_state_contracts import NOW, receipt, snapshot, spec


def state(value, previous=None):
    raw = dict(receipt(value), source_ref=f'{value:064x}')
    field = normalize_observation(raw, field_spec=spec(), available_at=NOW)
    return publication.assemble_household_state(
        snapshot=snapshot([field]).to_dict(), forecast=None, advisories=None,
        history={}, applicability={}, previous_state=previous, now=NOW)


def commit(store, candidate, **kwargs):
    return publication.publish_household_state(
        candidate, store=store, expected_current_id=candidate['previous_state_id'],
        guard=lambda: None, **kwargs)


def test_failed_write_keeps_old_id_old_expiry(tmp_path, monkeypatch):
    original = state(70)
    commit(tmp_path, original)
    pointer = tmp_path / 'current.json'
    before = pointer.read_bytes()
    update = state(71, original)
    replace = publication.os.replace

    def disk_full(src, dst, **kwargs):
        if Path(dst) == pointer:
            assert Path(src).read_bytes() != before
            raise OSError(errno.ENOSPC, 'simulated full disk at rename')
        return replace(src, dst, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(publication.os, 'replace', disk_full)
        with pytest.raises(OSError) as failure:
            commit(tmp_path, update)
        assert failure.value.errno == errno.ENOSPC
    assert pointer.read_bytes() == before
    recovered = publication.read_current(tmp_path)
    assert recovered == original
    restored = restore_shared_snapshot(recovered['snapshot']).to_dict()
    assert restored['fields'][spec()['key']]['valid_until'] == receipt()['valid_until']
    commit(tmp_path, update)
    assert publication.read_current(tmp_path) == update


def test_atomic_state_commit(tmp_path):
    original = state(70)
    commit(tmp_path, original)
    update = state(71, original)
    competitor = state(72, original)
    observed = []

    def at_pointer(candidate):
        assert candidate == update
        observed.append(publication.read_current(tmp_path))
        with pytest.raises(BlockingIOError):
            commit(tmp_path, competitor)

    commit(tmp_path, update, before_pointer=at_pointer)
    assert observed == [original]
    with pytest.raises(ValueError, match='predecessor changed'):
        commit(tmp_path, competitor)
    assert publication.read_current(tmp_path) == update
