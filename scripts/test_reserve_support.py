from datetime import datetime, timedelta, timezone

import pytest
from reserve_support import support


def hour(index, *segments):
    origin = datetime(2026, 11, 1, 7, tzinfo=timezone.utc)
    return dict(at=(origin+timedelta(hours=index)).isoformat(), item=613,
                bank=origin.isoformat(), source='a'*64, segments=segments)


def test_ties_and_recovery_do_not_erase_exposure():
    row = hour(0, (0, 1, 40, 'b'*64), (1, 2, 30, 'b'*64),
               (2, 2.75, 29, 'b'*64), (2.75, 3600, 99, 'b'*64))
    result = support([row])
    assert result['at_or_below_40_seconds'] == 2.75
    assert result['below_30_seconds'] == .75
    assert result['minimum'] == 29
    assert result['missing_seconds'] == 0


def test_repeated_local_hour_and_stream_change_preserve_gap():
    rows = [hour(0, (0, 3599, 71, 'b'*64)), hour(1),
            hour(2, (3, 15, 39, 'c'*64), (17, 3600, 55, 'd'*64))]
    result = support(iter(rows))
    assert result['missing_seconds'] == 3606
    assert result['longest_gap_seconds'] == 3604
    assert result['stream_changes'] == 2
    assert result['at_or_below_40_seconds'] == 12
    assert result['first_minimum_at'] == '2026-11-01T09:00:03+00:00'


def test_no_readings_is_unknown():
    result = support([hour(0)])
    assert result['minimum'] is None and result['first_minimum_at'] is None
    assert result['longest_gap_seconds'] == result['missing_seconds'] == 3600


@pytest.mark.parametrize('rows', [
    [], [hour(0), hour(2)], [hour(0), hour(0)],
    [hour(0), dict(hour(1), item=614)],
    [hour(0), dict(hour(1), bank=hour(1)['at'])],
    [hour(0, (0, 100, 40, 'b'*64), (99, 150, 40, 'c'*64))],
    [hour(0, (0, 10, float('nan'), 'b'*64))],
    [hour(0, (0, 10, 40, 'bad'))],
    [hour(0, (0, 10, 40, 'b'*64), (10, 30, 50, 'b'*64)), dict(hour(1), source='bad')],
])
def test_invalid_evidence_fails(rows):
    with pytest.raises(ValueError):
        support(rows)


def test_missing_archive_cannot_be_treated_as_known_empty():
    with pytest.raises(ValueError):
        support([dict(at=hour(0)['at'], missing=True)])


def test_one_year_bound_and_hour_density():
    with pytest.raises(ValueError):
        support(hour(i) for i in range(366*24+1))
    with pytest.raises(ValueError):
        support([hour(0, *((i, i+1, 50, 'a'*64) for i in range(1001)))])


def test_leading_and_trailing_missing_time_is_not_exposure():
    result = support([hour(0, (120, 123.000001, 29, 'a'*64)), hour(1)])
    assert result['missing_seconds'] == 7196.999999
    assert result['longest_gap_seconds'] == 7076.999999
    assert result['below_30_seconds'] == 3.000001
