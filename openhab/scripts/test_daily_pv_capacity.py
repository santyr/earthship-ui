"""Storage edges for actual daily issuance. Approximate a full archive with sparse files."""
from contextlib import contextmanager
from types import SimpleNamespace
import os
import pytest
import daily_pv_worker as worker

LIMIT = 32 * 1024**3
COUNT = 32768
RESERVE = 8192
SIZE = 2707101


def original(path, length):
    with path.open('xb') as f:
        os.fchmod(f.fileno(), 0o600)
        f.truncate(length)
    assert path.stat().st_blocks < 512


def budget(root, size=SIZE, guard=lambda: None):
    return worker.component_capacity(root, size, guard=guard)


def test_full_previous_daily_namespace_can_retain_the_next_original(tmp_path):
    geometry = tmp_path / 'geometry'
    geometry.mkdir(mode=0o700)
    original(tmp_path / 'old.receipt.json', 2143441118)
    original(geometry / 'prior.json', 3736674)
    checks = []
    summary = budget(tmp_path, guard=lambda: checks.append(True))
    assert summary == dict(remaining_bytes=LIMIT - 2147177792 - SIZE - RESERVE,
                           remaining_entries=COUNT - 5, byte_limit=LIMIT,
                           entry_limit=COUNT)
    assert checks == [True]
    assert (tmp_path / 'old.receipt.json').stat().st_size == 2143441118


def test_inclusive_boundary_accounts_for_both_files_before_writing(tmp_path):
    original(tmp_path / 'receipt', LIMIT - SIZE - RESERVE)
    assert budget(tmp_path)['remaining_bytes'] == 0
    with pytest.raises(ValueError, match='capacity exhausted'):
        budget(tmp_path, SIZE+1)
    assert list(tmp_path.iterdir()) == [tmp_path / 'receipt']


def test_count_and_pressure_callbacks_stay_bounded(tmp_path, monkeypatch):
    path = tmp_path / 'sample'
    original(path, 1)
    with os.scandir(tmp_path) as items:
        entry = next(items)
        assert entry.stat(follow_symlinks=False).st_size == 1
    called = []
    n = COUNT - 2
    @contextmanager
    def scan(dirpath):
        assert dirpath == tmp_path
        yield (entry for _ in range(n))
    with monkeypatch.context() as m:
        m.setattr(worker.os, 'scandir', scan)
        assert budget(tmp_path, guard=lambda: called.append(True))['remaining_entries'] == 0
        assert len(called) == n//100 + 1
        n += 1
        with pytest.raises(ValueError, match='capacity exhausted'):
            budget(tmp_path)


def test_free_space_reserve_is_still_required(tmp_path, monkeypatch):
    free = SIZE + RESERVE + 32*1024**2
    monkeypatch.setattr(worker.shutil, 'disk_usage', lambda p: SimpleNamespace(free=free))
    budget(tmp_path)
    free -= 1
    with pytest.raises(ValueError, match='headroom exhausted'):
        budget(tmp_path)


@pytest.mark.parametrize('damage', ['hardlink', 'symlink', 'extra', 'public'])
def test_wider_budget_does_not_admit_invalid_files(tmp_path, damage):
    p = tmp_path / 'original'
    original(p, 1)
    if damage == 'hardlink':
        os.link(p, tmp_path / 'other')
    if damage == 'symlink':
        (tmp_path / 'other').symlink_to(p)
    if damage == 'extra':
        (tmp_path / 'unexpected').mkdir(mode=0o700)
    if damage == 'public':
        p.chmod(0o644)
    with pytest.raises(ValueError, match='original daily capacity'):
        budget(tmp_path)


def test_pressure_refusal_propagates(tmp_path):
    def refuse():
        raise TimeoutError('yield')
    with pytest.raises(TimeoutError, match='yield'):
        budget(tmp_path, guard=refuse)
