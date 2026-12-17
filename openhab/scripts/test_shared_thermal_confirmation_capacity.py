"""Exercise the exact eligible hourly window without scanning sealed slots."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from itertools import repeat
from types import SimpleNamespace
from pathlib import Path
import pytest

from household import shared_thermal_schedule as schedule
from household.state_storage import MAX_DIRECTORY_OBJECTS


@pytest.mark.parametrize("minute", (0, 59))
def test_search_stops_only_when_every_reachable_utc_hour_already_has_a_fixed_origin(tmp_path, monkeypatch, minute):
    directory = tmp_path / schedule.BUCKET
    directory.mkdir(mode=0o700)
    scans = []
    guard_calls = []
    real = schedule.os.scandir
    def observe(path):
        if Path(path)==directory:
            scans.append(path)
        return real(path)
    monkeypatch.setattr(schedule.os, 'scandir', observe)
    now=datetime(2026,11,1,8,minute,tzinfo=timezone.utc)
    first=now.replace(minute=0)
    hours={(first-timedelta(hours=j)).isoformat() for j in range(37)}

    def select(at, seen):
        return schedule._candidate(tmp_path,seen,at,lambda:guard_calls.append(1),lambda:at)
    assert select(now,hours) is None
    assert guard_calls and scans==[]
    # The earliest admissible issue could occur in the partial hour 36 hours back.
    assert select(now,hours-{(first-timedelta(hours=36)).isoformat()}) is None
    assert select(now,hours-{first.isoformat()}) is None
    assert select(first+timedelta(hours=1),hours) is None
    assert len(scans)==3


def test_confirmation_reader_bound_matches_the_existing_directory_admission(tmp_path,monkeypatch):
    assert schedule.MAX_CONFIRMATION_SCAN_ENTRIES==MAX_DIRECTORY_OBJECTS
    bucket=tmp_path/schedule.BUCKET
    bucket.mkdir(mode=0o700)
    count=MAX_DIRECTORY_OBJECTS
    @contextmanager
    def scan(path):
        assert path==bucket
        yield repeat(SimpleNamespace(name='non-marker'), count)
    monkeypatch.setattr(schedule.os,'scandir',scan)
    now=datetime(2026,12,14,18,tzinfo=timezone.utc)
    assert schedule._candidate(tmp_path,set(),now,lambda:None,lambda:now) is None
    count+=1
    with pytest.raises(ValueError,match='bounded thermal confirmation inventory'):
        schedule._candidate(tmp_path,set(),now,lambda:None,lambda:now)
