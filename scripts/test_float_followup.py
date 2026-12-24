from datetime import datetime, timedelta, timezone
import pytest
from float_followup import follow

T = datetime(2026, 10, 31, 18, tzinfo=timezone.utc)
S = 'b'*64


def hours():
    return [dict(at=(T+timedelta(hours=i)).isoformat(), bank=T.isoformat(), item=613,
                 source='c'*64, segments=[[0, 3600, 95-i, S]]) for i in range(22)]


def test_actual_boundary_and_dst_fallback():
    data = hours()
    data[0]['segments'] = [[0, 30, 40, S], [30, 3600, 98, S]]
    data[-1]['segments'] = [[0, 1, 74, S], [1, 3600, 35, S]]
    r = follow(T+timedelta(seconds=30), data)
    assert r['elapsed_seconds'] == 21*3600-30
    assert (r['start'], r['low'], r['end']) == (98, 74, 74)
    assert r['missing_seconds'] == 0


def test_gap_and_endpoint_unknown():
    data = hours()
    data[1]['segments'][0][0] = 10
    data[-1]['segments'][0][0] = 0.01
    r = follow(T, data)
    assert r['missing_seconds'] == 10
    assert r['end'] is None and r['low'] == 75


def test_different_stream_is_censored():
    data = hours()
    data[1]['segments'][0][-1] = 'f'*64
    assert follow(T, data)['status'] == 'source_change'


def test_absent_hour_is_not_interpolated():
    data = hours()
    del data[2]
    assert follow(T, data)['status'] == 'missing_hour'


def test_duplicate_hour_refused():
    data = hours()
    with pytest.raises(ValueError):
        follow(T, data+[data[0]])


def test_source_changes_outside_window_do_not_disqualify_readings():
    data = hours()
    data[0]['segments'] = [[0, 10, 50, 'f'*64], [10, 3600, 92, S]]
    data[-1]['segments'] = [[0, 1, 75, S], [1, 3600, 60, 'f'*64]]
    r = follow(T+timedelta(seconds=10), data)
    assert r['status'] == 'covered'
    assert (r['start'], r['end']) == (92, 75)


def test_switch_exactly_at_inclusive_target_censors():
    data = hours()
    data[-1]['segments'][0][-1] = 'e'*64
    assert follow(T, data)['status'] == 'source_change'
