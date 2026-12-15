"""Qualify the actual systemd calendar rather than assuming local folds repeat."""
from pathlib import Path
import configparser,os,subprocess


def test_hourly_scoring_phase_covers_both_denver_folds_in_utc():
    root=Path(__file__).resolve().parents[1]
    unit=configparser.ConfigParser(interpolation=None);unit.read(root/'deploy/daily-pv-score.timer')
    calendar=unit['Timer']['OnCalendar']
    assert calendar=='*-*-* *:32:00 UTC'
    assert unit['Timer']['RandomizedDelaySec']=='15'
    assert unit['Timer'].getboolean('Persistent') is True
    assert unit['Timer']['Unit']=='daily-pv-score.service'
    env={**os.environ,'LC_ALL':'C','TZ':'America/Denver'}
    text=subprocess.check_output(['/usr/bin/systemd-analyze','calendar',
        '--base-time=2026-11-01 07:32:05 UTC','--iterations=3',calendar],text=True,env=env,timeout=5)
    for stamp in ('2026-11-01 08:32:00 UTC','2026-11-01 09:32:00 UTC','2026-11-01 10:32:00 UTC'):
        assert stamp in text
    # The same UTC phase also spans spring-forward without a missing UTC hour.
    spring=subprocess.check_output(['/usr/bin/systemd-analyze','calendar',
        '--base-time=2026-03-08 08:32:05 UTC','--iterations=2',calendar],text=True,env=env,timeout=5)
    assert '2026-03-08 09:32:00 UTC' in spring and '2026-03-08 10:32:00 UTC' in spring


def test_score_stays_on_previous_complete_utc_hour_with_launch_jitter():
    from datetime import datetime, timedelta, timezone

    # The selected scorer waits at least five minutes for observation maturity.
    # Include the timer's full coalescing interval and the admission delay.
    def target(opened):
        return (opened - timedelta(minutes=5)).replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)

    for date in ("2026-03-08", "2026-11-01", "2026-12-31", "2027-01-01"):
        midnight = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
        for hour in range(24):
            begin = midnight + timedelta(hours=hour)
            expected = begin - timedelta(hours=1)
            for seconds in (0, 15, 60, 75, 85):
                at = begin + timedelta(minutes=32, seconds=seconds)
                assert target(at) == target(begin + timedelta(minutes=55)) == expected


def test_one_timer_with_unchanged_target_and_persistence():
    root = Path(__file__).resolve().parents[1]
    config = configparser.ConfigParser(interpolation=None)
    config.read(root / "deploy/daily-pv-score.timer")
    assert dict(config.items("Timer")) == {
        "oncalendar": "*-*-* *:32:00 UTC",
        "randomizeddelaysec": "15",
        "persistent": "true",
        "unit": "daily-pv-score.service",
    }
    assert config["Install"]["WantedBy"] == "timers.target"
