"""Run the installed calendar evaluator across Denver's clock changes."""
from pathlib import Path
import configparser,os,re,subprocess
import pytest

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('name,minute,second',[
    ('weathernext-ingest',41,0),('weathernext-publish',47,0),
    ('weathernext-evaluate',52,0),('daily-pv-potential',48,45),
    ('weather-sensitivity',18,0),('weathernext-capabilities',50,0),
])
@pytest.mark.parametrize('base,first_hour',[
    ('2026-11-01 07:59:59 UTC','2026-11-01 08'),
    ('2026-03-08 08:59:59 UTC','2026-03-08 09'),
])
def test_refresh_calendar_keeps_hourly_cadence_through_clock_changes(name,minute,second,base,first_hour):
    unit=configparser.ConfigParser(interpolation=None)
    unit.read(ROOT/'deploy'/f'{name}.timer')
    calendar=unit['Timer']['OnCalendar']
    assert calendar==f'*-*-* *:{minute:02}:{second:02} UTC'
    text=subprocess.check_output(['/usr/bin/systemd-analyze','calendar',
        '--base-time='+base,'--iterations=2',calendar],text=True,
        env={**os.environ,'LC_ALL':'C','TZ':'America/Denver'},timeout=5)
    stamps=list(dict.fromkeys(re.findall(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} UTC',text)))
    from datetime import datetime,timedelta
    first=datetime.strptime(first_hour,'%Y-%m-%d %H').replace(minute=minute,second=second)
    assert stamps==[(first+timedelta(hours=i)).strftime('%Y-%m-%d %H:%M:%S UTC') for i in range(2)]
