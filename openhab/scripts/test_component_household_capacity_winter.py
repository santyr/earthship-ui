"""A new paired quota must also be readable, explicit and reversible below the old ceilings."""
from types import SimpleNamespace

import pytest

import component_household_capacity as capacity
from test_component_household_capacity_publication import namespace

POLICY = 'paired-16g-96k-forecasts64k-outcomes32k-v1'
GIB = 1024**3


def test_only_an_explicit_selection_expands_the_archive(monkeypatch):
    monkeypatch.delenv(capacity.POLICY_ENV, raising=False)
    assert capacity.archive_limits() == (10000, 2*GIB)
    assert capacity.forecast_entry_limit() == 10000
    assert capacity.reader_entry_limit('forecasts') == 20000
    monkeypatch.setenv(capacity.POLICY_ENV, POLICY)
    assert capacity.archive_limits() == (98304, 16*GIB)
    assert capacity.forecast_entry_limit() == capacity.reader_entry_limit('forecasts') == 65536
    assert capacity.reader_entry_limit('outcomes') == 32768
    for bucket in ('owners', 'packages'):
        assert capacity.reader_entry_limit(bucket) == 10000
    previous = capacity.PAIRED_NAMESPACE_POLICY
    assert capacity.archive_limits(previous) == (49152, 8*GIB)
    assert capacity.reader_entry_limit('forecasts', previous) == 32768
    assert capacity.reader_entry_limit('outcomes', previous) == 16384
    monkeypatch.setenv(capacity.POLICY_ENV, POLICY + '-unknown')
    with pytest.raises(ValueError, match='known calibrated archive policy'):
        capacity.archive_limits()


@pytest.mark.parametrize('forecasts,outcomes,writes,admitted', [
    (65532, 1, ('forecasts',), True),
    (65533, 1, ('forecasts',), False),
    (65536, 1, ('outcomes',), True),
    (65537, 1, ('outcomes',), False),
    (1, 32764, ('outcomes',), True),
    (1, 32765, ('outcomes',), False),
    (1, 32768, ('forecasts',), True),
    (1, 32769, ('forecasts',), False),
    # Include the two directories and the reserved entries in the aggregate.
    (65530, 32768, ('forecasts',), True),
    (65531, 32768, ('forecasts',), False),
])
def test_bounded_recovery(tmp_path, monkeypatch, forecasts, outcomes, writes, admitted):
    namespace(monkeypatch, tmp_path, forecasts, outcomes)
    calls = []
    options = dict(write_buckets=writes, policy=POLICY, guard=lambda: calls.append(True))
    if admitted:
        capacity.capacity(tmp_path, 1, **options)
        assert len(calls) == (forecasts + outcomes + 2)//100 + 1
    else:
        with pytest.raises(ValueError, match='capacity exhausted'):
            capacity.capacity(tmp_path, 1, **options)


def test_preserve_byte_budget_and_actual_disk_reserve(tmp_path, monkeypatch):
    namespace(monkeypatch, tmp_path, 2, 1, total_bytes=16*GIB-100)
    options = dict(policy=POLICY, guard=lambda: None)
    capacity.capacity(tmp_path, 100, **options)
    with pytest.raises(ValueError, match='capacity exhausted'):
        capacity.capacity(tmp_path, 101, **options)
    monkeypatch.setattr(capacity.shutil, 'disk_usage', lambda path: SimpleNamespace(free=32*1024**2+99))
    with pytest.raises(ValueError, match='disk reserve'):
        capacity.capacity(tmp_path, 100, **options)


def test_readable_with_old_policy_only_before_boundary(tmp_path, monkeypatch):
    namespace(monkeypatch, tmp_path, 32765, 16381)
    old = capacity.PAIRED_NAMESPACE_POLICY
    options = dict(guard=lambda: None)
    with pytest.raises(ValueError, match='capacity exhausted'):
        capacity.capacity(tmp_path, 1, policy=old, **options)
    capacity.capacity(tmp_path, 1, policy=POLICY, **options)
