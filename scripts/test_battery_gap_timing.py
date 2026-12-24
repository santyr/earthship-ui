from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import pytest
from battery_gap_timing import classify, window

T = datetime(2026, 12, 1, tzinfo=timezone.utc)


def pair(expiry=60, recorded=61, persisted=61.01):
    at = lambda s: T + timedelta(seconds=s)
    return (SimpleNamespace(end=at(60), record=SimpleNamespace(valid_until=at(expiry))),
            SimpleNamespace(start=at(max(recorded, persisted)), persisted_at=at(persisted),
                            record=SimpleNamespace(recorded_at=at(recorded))))


def test_delay_and_expiry_are_disjoint():
    assert classify(*pair()) == (10000, 1000000, 0)
    assert classify(*pair(90, 60, 60.005)) == (5000, 0, 0)
    assert classify(*pair(90, 61)) == (10000, 0, 1000000)
    assert classify(*pair(60, 61, 60)) == (0, 1000000, 0)


def test_overlap_or_clipped_start_refused():
    with pytest.raises(ValueError):
        classify(*pair(60, 58, 59))
    a, b = pair()
    b.start += timedelta(seconds=1)
    with pytest.raises(ValueError):
        classify(a, b)


def test_clip_prefix_and_suffix_in_chronological_order():
    # A late arrival after expiry. The issue is 15 s into the first hour.
    gaps = [[] for _ in range(25)]
    gaps[0] = [(14_000_000, 2_000_000, 500_000, 1_500_000, 0)]
    gaps[24] = [(14_000_000, 2_000_000, 500_000, 0, 1_500_000)]
    assert window(gaps, 24) == (500_000, 500_000, 1_000_000)


@pytest.mark.parametrize('row', [(0, 10, 5, 0, 0), (0, 10, 10, 1, -1),
                                 (0, 10, 8, 1, 1), (3599999999, 2, 2, 0, 0)])
def test_invalid_accounting(row):
    with pytest.raises(ValueError):
        window([[row]] + [[]]*24, 24)


def test_boundary_only_gaps_are_excluded():
    gaps = [[] for _ in range(73)]
    gaps[0] = [(14_000_000, 1_000_000, 0, 1_000_000, 0)]
    gaps[-1] = [(15_000_000, 1_000_000, 0, 1_000_000, 0)]
    assert window(gaps, 72) == (0, 0, 0)


def test_repeated_gap_cannot_double_count_time():
    with pytest.raises(ValueError):
        window([[(20, 10, 10, 0, 0)]*2] + [[]]*24, 24)
