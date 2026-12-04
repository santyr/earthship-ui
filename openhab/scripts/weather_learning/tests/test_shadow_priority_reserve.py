import pytest

from weather_learning import scenario_retention, shadow, shadow_capacity
from weather_learning.worker import collector_lock


def test_reserve_profile_binds_to_the_named_owner(tmp_path, monkeypatch):
    monkeypatch.setenv(shadow_capacity.CAPACITY_ROOT, str(tmp_path))
    for name, reserved in (
        (shadow_capacity.EXPANDED_PROFILE, 6144),
        (shadow_capacity.PRIORITY_PROFILE, 8192),
    ):
        monkeypatch.setenv(shadow_capacity.CAPACITY_PROFILE, name)
        profile = shadow_capacity.expanded_capacity(tmp_path)
        assert profile == (65536, 5 * 1024**3, 2 * 1024**3, reserved, 1024**3)
        assert shadow_capacity.expanded_capacity(tmp_path / 'other') is None


def test_optional_admission_leaves_a_priority_slot_and_retry_at_capacity(tmp_path, monkeypatch):
    monkeypatch.setenv(shadow_capacity.CAPACITY_ROOT, str(tmp_path))
    monkeypatch.setenv(shadow_capacity.CAPACITY_PROFILE, shadow_capacity.PRIORITY_PROFILE)
    monkeypatch.setattr(
        shadow_capacity, 'PRIORITY_CAPACITY',
        shadow_capacity.PRIORITY_CAPACITY._replace(files=2, priority_files=1),
    )
    store = shadow.ShadowStore(tmp_path)
    optional = tmp_path / 'scenario-reports'
    optional.mkdir()
    guard = lambda: None
    scenario_retention._write(store, optional / 'approved.json', {'optional': 1}, guard)
    refused = optional / 'refused.json'
    with pytest.raises(ValueError, match='shared core file reserve unavailable'):
        scenario_retention._write(store, refused, {'optional': 2}, guard)
    assert not refused.exists()

    priority = tmp_path / 'issues' / 'approved.json'
    store._write(priority, {'priority': 1}, immutable=True)
    store._write(priority, {'priority': 1}, immutable=True)
    with pytest.raises(shadow_capacity.ShadowCapacityRefusal) as error:
        store._write(priority.with_name('refused.json'), {'priority': 2}, immutable=True)
    assert error.value.diagnostic['resource'] == 'archive_files'
    assert priority.read_bytes() == b'{"priority":1}'


def test_optional_admission_and_commit_use_the_priority_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(shadow, 'ARCHIVE_COMMIT_WAIT_SECONDS', 0)
    store = shadow.ShadowStore(tmp_path)
    optional = tmp_path / 'scenario-reports'
    optional.mkdir()
    target = optional / 'original.json'
    lock = tmp_path / shadow.ARCHIVE_COMMIT_LOCK
    capacity = scenario_retention._capacity

    def assert_locked(*args, **kwargs):
        with pytest.raises(BlockingIOError):
            with collector_lock(lock):
                pytest.fail('archive admission ran without the shared commit lock')
        return capacity(*args, **kwargs)

    monkeypatch.setattr(scenario_retention, '_capacity', assert_locked)
    with collector_lock(lock):
        with pytest.raises(BlockingIOError):
            scenario_retention._write(store, target, {'optional': 1}, lambda: None)
    assert not target.exists()
    scenario_retention._write(store, target, {'optional': 1}, lambda: None)
    assert target.read_bytes() == b'{"optional":1}'
