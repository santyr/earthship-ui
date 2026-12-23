"""Check the deployed calendar against Denver cutoffs and both DST changes."""
import configparser
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import re
import subprocess
from zoneinfo import ZoneInfo

import pytest

from household_native_daily import training_cutoff


@pytest.mark.parametrize("day", ["2026-12-23", "2027-03-14", "2027-11-07"])
def test_learner_starts_after_issuer_burst(day):
    unit = Path(__file__).resolve().parents[1] / "deploy/thermal-native-six-hourly.timer"
    config = configparser.ConfigParser()
    config.read(unit)
    timer = config["Timer"]
    assert timer["Unit"] == "thermal-native-daily.service"
    assert timer.getboolean("Persistent")
    assert timer["AccuracySec"] == "1s"
    name = "America/Denver"
    zone = ZoneInfo(name)
    start = datetime.fromisoformat(day).replace(tzinfo=zone)
    output = subprocess.check_output(
        ["systemd-analyze", "calendar", "--iterations=5",
         f"--base-time={day} 00:00:00 {name}", timer["OnCalendar"]],
        text=True, env=dict(os.environ, LC_ALL="C", TZ=name), timeout=5)
    times = re.findall(r"(?:Next elapse|Iteration #\d+): \w+ (\d+-\d+-\d+ \d+:\d+:\d+)", output)
    assert len(times) == 5
    for n, stamp in enumerate(times):
        boundary = start + timedelta(hours=6*n)
        trigger = datetime.fromisoformat(stamp).replace(tzinfo=zone)
        assert trigger == boundary + timedelta(minutes=52, seconds=30)
        for delay in (0, 1, 17*60):
            assert training_cutoff(trigger + timedelta(seconds=delay), name,
                                   cadence="six_hourly") == boundary.astimezone(timezone.utc)
