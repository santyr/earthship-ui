"""Local calendar boundaries for the independent daily PV compiler."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from daily_pv_worker import projection_dates


ZONE = "America/Denver"


def weather(today, count=10):
    start = today + timedelta(days=1)
    midnight = datetime.combine(start, time.min, ZoneInfo(ZONE))
    rows = [{"date": (start + timedelta(days=i)).isoformat(),
             "hours": [{"at": (midnight + timedelta(days=i)).isoformat()}]}
            for i in range(count)]
    return midnight.astimezone(timezone.utc), {"days": rows}


@pytest.mark.parametrize("today", [date(2026,12,13), date(2026,3,8),
                                   date(2026,11,1), date(2026,12,31)])
def test_midnight_interval_uses_current_calendar(today):
    end, detail = weather(today)
    for minutes in (60,14,1):
        dates = projection_dates(detail, end - timedelta(minutes=minutes), ZONE)
        assert dates == [(today + timedelta(days=i)).isoformat() for i in range(10)]
    assert len(detail["days"]) == 10
    assert projection_dates(detail, end, ZONE) == [r["date"] for r in detail["days"]]


def test_no_fabricated_interval_or_extension():
    end, detail = weather(date(2026,12,13), 1)
    assert projection_dates(detail, end-timedelta(minutes=14), ZONE) == ["2026-12-13", "2026-12-14"]
    assert projection_dates(detail, end-timedelta(minutes=61), ZONE) == ["2026-12-14"]
    detail["days"][0]["hours"][0]["at"] = (end+timedelta(hours=1)).isoformat()
    assert projection_dates(detail, end-timedelta(minutes=14), ZONE) == ["2026-12-14"]
    detail["days"][0]["hours"] = []
    assert projection_dates(detail, end-timedelta(minutes=14), ZONE) == ["2026-12-14"]


def test_do_not_hide_invalid_final_day():
    end, detail = weather(date(2026,12,13))
    detail["days"][-1]["date"] = detail["days"][-2]["date"]
    with pytest.raises(ValueError, match="consecutive"):
        projection_dates(detail, end-timedelta(minutes=14), ZONE)
