from hashlib import sha256
import json
import pytest
from batch import remaining, schedule


KEY = 'c'*64
NAME = 'a'*64+'.multiday-retention-v2.json'
ROW = dict(name=NAME, retention_id=KEY, origin='2026-12-08T11:00:15+00:00')


def pending(root, rows=(ROW,), active=None, archive=None):
    index = dict(origins=active or {}, archive=archive or {})
    return list(remaining(rows, root, index, root, lambda: None))


def test_pending_once(tmp_path):
    assert pending(tmp_path) == [ROW]
    with pytest.raises(ValueError, match='distinct'):
        pending(tmp_path, (ROW, ROW))


def test_active_identity(tmp_path):
    marker = str(tmp_path / 'forecasts' / NAME)
    assert not pending(tmp_path, active={KEY: dict(marker_path=marker)})
    with pytest.raises(ValueError, match='active marker'):
        pending(tmp_path, active={KEY: dict(marker_path=marker+'x')})


def test_archive_identity(tmp_path, monkeypatch):
    entry = dict(retention_id=KEY)
    monkeypatch.setattr(schedule, '_read_archive_page', lambda *a: ({}, {NAME: entry}))
    assert not pending(tmp_path, archive={'aa':'pin'})
    entry['retention_id'] = 'b'*64
    with pytest.raises(ValueError, match='archived membership'):
        pending(tmp_path, archive={'aa':'pin'})


def test_resume_verifies_bytes(tmp_path):
    folder = tmp_path / 'reports'
    folder.mkdir(mode=0o700)
    pin = sha256(b'original').hexdigest()
    summary = folder / (KEY+'.private.json')
    summary.write_text(json.dumps(dict(origin=ROW['origin'], report_sha256=pin)))
    report = folder / (pin+schedule.SUFFIX)
    report.write_bytes(b'original')
    for path in (summary, report):
        path.chmod(0o600)
    assert not pending(tmp_path)
    report.write_bytes(b'changed')
    with pytest.raises(ValueError, match='changed private'):
        pending(tmp_path)
