"""Read-only score coverage by original hour, independent of report cohort."""
from datetime import datetime, timedelta, timezone

import pytest

from household import shared_energy_schedule as schedule
from household.codec import canonical
from household_state_audit import score_continuity

START = datetime(2026, 11, 1, 7, tzinfo=timezone.utc)
DUE = START + timedelta(hours=1, minutes=5, seconds=15)


@pytest.fixture
def ledger(tmp_path):
    bucket = tmp_path / 'outcomes'
    bucket.mkdir(mode=0o700)
    path = bucket / 'shared-index.json'
    index = schedule._index(path, tmp_path, START)
    row = dict(state_id='a'*64, origin_id='b'*64, cohort_id='c'*64,
               issued_at=(START + timedelta(seconds=15)).isoformat(),
               score_file_sha256=None, retry_after=DUE.isoformat())
    index['origins'][START.isoformat()] = row

    def run(now=DUE, hours=1, guard=lambda: None, fill=False):
        if fill:
            for i in range(1, hours):
                delta = timedelta(hours=i)
                index["origins"][(START + delta).isoformat()] = dict(
                    row, issued_at=(START + delta + timedelta(seconds=15)).isoformat(),
                    retry_after=(DUE + delta).isoformat())
        path.write_bytes(canonical(index))
        path.chmod(0o600)
        return score_continuity(tmp_path, tmp_path, start=START, hours=hours,
                                now=now, guard=guard)
    return run, row, path


def test_boundary_and_absent_hour_are_distinct(ledger):
    run, _, _ = ledger
    assert run(DUE - timedelta(microseconds=1))['rows'][0]['targets']['1']['soc'] == 'not_mature'
    report = run(hours=2)
    assert report['rows'][0]['targets']['1']['soc'] == 'awaiting_assessment'
    assert report['rows'][1]['status'] == 'not_indexed'
    assert report['rows'][1]['hour'] == '2026-11-01T08:00:00+00:00'
    assert report['rows'][0]['targets']['6']['load'] == 'not_mature'


def test_missing_or_changed_evidence_is_not_coverage(ledger):
    run, row, path = ledger
    row['score_file_sha256'] = 'e'*64
    with pytest.raises((FileNotFoundError, ValueError)):
        run()
    row['score_file_sha256'] = None
    def change():
        path.write_bytes(path.read_bytes().replace(b'a'*64, b'f'*64))
    with pytest.raises(ValueError, match='changed'):
        run(guard=change)


@pytest.mark.parametrize('hours', [0, 49, True])
def test_window_is_bounded(ledger, hours):
    with pytest.raises(ValueError):
        ledger[0](hours=hours)


def test_separate_domains_and_assessment_clock(ledger, monkeypatch):
    run, row, _ = ledger
    row['score_file_sha256'] = 'e'*64
    assessed = DUE + timedelta(hours=2)
    def score(store, entry):
        assert entry == row
        return dict(inputs=dict(assessed_at=assessed.isoformat()),
                    output=dict(by_horizon={'1':dict(soc=dict(status='scored'),
                                                     load=dict(status='insufficient_coverage'))}))
    monkeypatch.setattr(schedule, 'read_score', score)
    with pytest.raises(ValueError, match='future'):
        run()
    first = run(assessed + timedelta(hours=4))['rows'][0]
    assert first['targets']['1']['load'] == 'insufficient_coverage'
    assert first['targets']['1']['soc'] == 'scored'
    assert first['targets']['6']['soc'] == 'awaiting_assessment'
    assert first['assessed_at'] == assessed.isoformat()


def test_other_audit_modes_are_exclusive(tmp_path):
    from household_state_audit import main

    args = ['--score-continuity-store', str(tmp_path),
            '--shared-score-owner', str(tmp_path), '--score-hour-start', START.isoformat()]
    for rest in ([], ['--score-hours', '1', '--current-selected']):
        with pytest.raises(SystemExit) as exc:
            main(args + rest)
        assert exc.value.code == 2


def test_full_window_fits_and_does_not_renew_clocks(ledger):
    run, row, _ = ledger
    report = run(START + timedelta(hours=48), hours=48, fill=True)
    assert all(r["status"] == "indexed" for r in report["rows"])
    assert len(report['rows']) == 48
    assert report['rows'][0]['retry_after'] == row['retry_after']
    assert report['rows'][0]['targets']['1']['due_at'] == DUE.isoformat()
    assert len(canonical(report)) <= 65536
