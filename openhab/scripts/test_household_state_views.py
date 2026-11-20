"""Energy summaries retain the source intervals and Denver civil-day boundaries."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from household.forecast_views import remaining_local_day_intervals, summarize_forecast

ZONE = 'America/Denver'


def hourly(start, count):
    return [dict(start=(start + timedelta(hours=i)).isoformat(),
                 end=(start + timedelta(hours=i+1)).isoformat(), value=i+1)
            for i in range(count)]


def summarize(rows):
    product = dict(unit='kWh', temporal_kind='interval_total', scenario_id='baseline', intervals=rows)
    return summarize_forecast([product], start=rows[0]['start'], end=rows[-1]['end'],
        scenario_id='baseline', timezone=ZONE)


def test_daily_equals_interval_sum():
    rows = hourly(datetime(2026, 2, 4, 7, tzinfo=timezone.utc), 24)
    total = summarize(rows)
    assert total['total'] == sum(range(1,25))
    assert total['interval_count'] == 24


@pytest.mark.parametrize('month,day,hours', [(3,8,23), (11,1,25)])
def test_dst_energy_conserved(month, day, hours):
    start = datetime(2026, month, day, tzinfo=ZoneInfo(ZONE)).astimezone(timezone.utc)
    rows = hourly(start, hours + 2)
    kept = remaining_local_day_intervals(rows, origin=start.isoformat(), timezone=ZONE,
        distribution='uniform_within_native_step')
    assert len(kept) == hours
    assert datetime.fromisoformat(kept[-1]['end']).astimezone(ZoneInfo(ZONE)).hour == 0
    assert summarize(kept)['total'] == hours * (hours+1) // 2


def test_remaining_not_full_day():
    start = datetime(2026, 11, 2, 6, 30, tzinfo=timezone.utc)
    rows = hourly(start, 24)
    kept = remaining_local_day_intervals(rows, origin=start.isoformat(), timezone=ZONE,
        distribution='uniform_within_native_step')
    assert len(kept) == 1
    assert summarize(kept)['total'] == 0.5
    assert rows[0]['value'] == 1


@pytest.mark.parametrize('backward_minutes', [0, 30])
def test_inverted_or_zero_duration_cannot_add_energy(backward_minutes):
    start = datetime(2026, 11, 19, 7, tzinfo=timezone.utc)
    rows = hourly(start, 2)
    split = start + timedelta(hours=1)
    invalid_end = (split - timedelta(minutes=backward_minutes)).isoformat()
    rows.insert(1, dict(start=split.isoformat(), end=invalid_end, value=90))
    rows[-1]['start'] = invalid_end
    with pytest.raises(ValueError, match='positive native interval'):
        summarize(rows)
