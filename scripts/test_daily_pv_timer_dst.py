"""Qualify the actual systemd calendar rather than assuming local folds repeat."""
from pathlib import Path
import configparser,os,subprocess


def test_existing_hourly_scoring_phase_covers_both_denver_folds_in_utc():
    root=Path(__file__).resolve().parents[1]
    unit=configparser.ConfigParser(interpolation=None);unit.read(root/'deploy/daily-pv-score.timer')
    calendar=unit['Timer']['OnCalendar']
    assert calendar=='*-*-* *:55:00 UTC'
    assert unit['Timer']['RandomizedDelaySec']=='15'
    assert unit['Timer'].getboolean('Persistent') is True
    assert unit['Timer']['Unit']=='daily-pv-score.service'
    env={**os.environ,'LC_ALL':'C','TZ':'America/Denver'}
    text=subprocess.check_output(['/usr/bin/systemd-analyze','calendar',
        '--base-time=2026-11-01 07:55:05 UTC','--iterations=3',calendar],text=True,env=env,timeout=5)
    for stamp in ('2026-11-01 08:55:00 UTC','2026-11-01 09:55:00 UTC','2026-11-01 10:55:00 UTC'):
        assert stamp in text
    # The same UTC phase also spans spring-forward without a missing UTC hour.
    spring=subprocess.check_output(['/usr/bin/systemd-analyze','calendar',
        '--base-time=2026-03-08 08:55:05 UTC','--iterations=2',calendar],text=True,env=env,timeout=5)
    assert '2026-03-08 09:55:00 UTC' in spring and '2026-03-08 10:55:00 UTC' in spring
