"""Elapsed energy across Denver local-day boundaries."""
from datetime import datetime, timedelta

import pytest

from household.forecast_views import remaining_local_day_intervals, summarize_forecast


def hours(start, count):
    at = datetime.fromisoformat(start)
    return [dict(start=(at + timedelta(hours=i)).isoformat(),
                 end=(at + timedelta(hours=i+1)).isoformat(), value=1)
            for i in range(count)]


def remaining(rows):
    return remaining_local_day_intervals(
        rows, origin=rows[0]['start'], timezone='America/Denver',
        distribution='uniform_within_native_step')


def total(rows):
    product = dict(scenario_id='baseline', unit='kWh', temporal_kind='interval_total', intervals=rows)
    return summarize_forecast([product], scenario_id='baseline', start=rows[0]['start'],
                              end=rows[-1]['end'], timezone='America/Denver')['total']


@pytest.mark.parametrize('start,count', [('2026-03-08T07:00:00Z', 23), ('2026-11-01T06:00:00Z', 25)])
def test_dst_energy_conserved(start, count):
    rows = hours(start, count + 1)
    assert remaining(rows[:-2]) is None
    clipped = remaining(rows)
    assert len(clipped) == count
    assert total(clipped) == count


def test_remaining_not_full_day():
    rows = hours('2026-11-01T19:30:00Z', 24)
    assert total(remaining(rows)) == 11.5
    assert total(rows) == 24


def test_daily_equals_interval_sum():
    rows = hours('2026-12-24T07:00:00Z', 24)
    for i, row in enumerate(rows):
        row['value'] = i / 8
    assert total(remaining(rows)) == sum(row['value'] for row in rows)


@pytest.mark.parametrize('duration', [0, -1])
def test_invalid_duration_cannot_inflate_energy(duration):
    rows = hours('2026-12-24T07:00:00Z', 24)
    rows.insert(3, dict(start=rows[3]['start'], end=rows[3+duration]['start'], value=100))
    if duration < 0:
        rows.insert(4, rows[2].copy())
    with pytest.raises(ValueError):
        total(rows)


@pytest.mark.parametrize('bad', [True, float('nan'), float('inf'), None, 10**400, 1e308])
def test_invalid_energy_cannot_become_clipped_power(bad):
    rows = hours('2026-12-24T06:30:00Z', 1)
    rows[0]['value'] = bad
    with pytest.raises(ValueError):
        remaining(rows)
