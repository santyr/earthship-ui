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


def _interrupt_writer(store, update, after_replace, gate):
    """Only the disposable child skips normal finally blocks."""
    import os
    replace = os.replace

    def boundary(src, dst):
        if Path(dst) != store / 'current.json':
            return replace(src, dst)
        if after_replace:
            replace(src, dst)
        gate.send_bytes(b'ready')
        if not gate.poll(10) or gate.recv_bytes() != b'resume':
            os._exit(2)
        os._exit(71)

    os.replace = boundary
    commit(store, update)


@pytest.mark.parametrize('after_replace', [False, True])
def test_old_job_cannot_replace_newer(tmp_path, after_replace, monkeypatch):
    import multiprocessing
    monkeypatch.setattr("household.state_storage.MAX_READER_DRAIN_SECONDS", 0.05)
    ctx = multiprocessing.get_context('spawn')
    original = state(70)
    commit(tmp_path, original)
    update = state(71, original)
    late = state(72, original)
    # This child exits abruptly on purpose. A pipe avoids leaving named
    # synchronization semaphores to the multiprocessing resource tracker.
    parent, child = ctx.Pipe()
    expected = update if after_replace else original
    with parent, child:
        writer = ctx.Process(target=_interrupt_writer,
                             args=(tmp_path, update, after_replace, child))
        writer.start()
        child.close()
        try:
            assert parent.poll(10) and parent.recv_bytes() == b'ready'
            assert publication.read_current(tmp_path) == expected
            with pytest.raises(BlockingIOError):
                commit(tmp_path, late)
            parent.send_bytes(b'resume')
        finally:
            parent.close()
            writer.join(10)
            if writer.is_alive():
                writer.kill()
                writer.join(5)
            exitcode = writer.exitcode
            writer.close()
    assert exitcode == 71
    assert publication.read_current(tmp_path) == expected
    for candidate in (original, update):
        archive = tmp_path / 'objects' / (candidate['state_id'] + '.json')
        assert archive.read_bytes() == publication.canonical(candidate)
    if not after_replace:
        commit(tmp_path, update)
    with pytest.raises(ValueError, match='predecessor changed'):
        commit(tmp_path, late)
    assert publication.read_current(tmp_path) == update
    assert not list(tmp_path.glob('.state-*'))


def test_reader_survives_pointer_replacement(tmp_path, monkeypatch):
    import os
    original = state(70)
    commit(tmp_path, original)
    update = state(71, original)
    read = os.read
    pointer = tmp_path / 'current.json'
    old = pointer.stat().st_ino
    events = []

    def read_during_commit(fd, size):
        if not events and os.fstat(fd).st_ino == old:
            events.append('replace')
            commit(tmp_path, update)
        return read(fd, size)

    monkeypatch.setattr(os, 'read', read_during_commit)
    assert publication.read_current(tmp_path) in (original, update)
    assert events == ['replace']
    assert publication.read_current(tmp_path) == update


def test_unexpected_pointer_stage_preserved(tmp_path):
    original = state(70)
    commit(tmp_path, original)
    stage = tmp_path / publication._POINTER_STAGE
    stage.symlink_to(tmp_path / 'current.json')
    with pytest.raises(ValueError):
        commit(tmp_path, state(71, original))
    assert stage.is_symlink()
    assert publication.read_current(tmp_path) == original


def test_unrelated_state_files_untouched(tmp_path):
    legacy = tmp_path / ('.state-' + 'a' * 32)
    legacy.write_bytes(b'prior release evidence')
    stage = tmp_path / publication._POINTER_STAGE
    stage.write_bytes(b'{"partial":')
    stage.chmod(0o600)
    candidate = state(70)
    commit(tmp_path, candidate)
    assert publication.read_current(tmp_path) == candidate
    assert not stage.exists()
    assert legacy.read_bytes() == b'prior release evidence'


def test_reader_refuses_in_place_mutation(tmp_path, monkeypatch):
    import os
    original = state(70)
    commit(tmp_path, original)
    pointer = tmp_path / 'current.json'
    read = os.read

    def mutate(fd, size):
        raw = read(fd, size)
        pointer.write_bytes(raw + b' ')
        return raw

    monkeypatch.setattr(os, 'read', mutate)
    with pytest.raises(ValueError, match='private file changed'):
        publication.read_current(tmp_path)
