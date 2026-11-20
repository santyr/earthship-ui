from datetime import datetime, timedelta, timezone
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace

summarize = run_path(str(Path(__file__).with_name('report-household-charge-recovery.py')))['summarize']
origin = datetime(2026, 11, 19, tzinfo=timezone.utc)


def observations(values):
    return [SimpleNamespace(soc=value, start=origin+timedelta(hours=i), end=origin+timedelta(hours=i+1))
            for i, value in enumerate(values)]


def test_initial_low_before_later_discharge_and_return():
    rows = observations([80, 100, 100, 94, 94, 100])
    result = summarize(rows, [], rows[-1].end)
    first, second = result['segments']
    assert result['status'] == 'observed_return_to_prior_soc'
    assert first['start'] == rows[2].start.isoformat()
    assert first['end'] == rows[3].start.isoformat()
    assert second['end'] == rows[5].start.isoformat()


def test_partial_recovery_preserves_missing_tail_and_missing_power():
    rows = observations([99, 92, 96])
    result = summarize(rows, [], rows[-1].end + timedelta(minutes=10))
    segment = result['segments'][-1]
    assert result['status'] == 'return_not_observed_by_cutoff'
    assert segment['final_soc'] is None and segment['bms_missing_seconds'] == 600
    assert segment['terminal_charge_kwh'] is None and segment['terminal_discharge_kwh'] is None


def test_flat_or_absent_soc_cannot_establish_a_discharge():
    assert summarize([], [], origin)['status'] == 'no_supported_soc'
    rows = observations([90, 90, 92])
    assert summarize(rows, [], rows[-1].end) == dict(status='no_observed_decline', segments=[])


def test_soc_gaps_identify_earliest_longest_interruption_and_missing_tail():
    gaps = run_path(str(Path(__file__).with_name('report-household-charge-recovery.py')))['coverage_gaps']
    rows = observations([100, 93, 94, 95, 96, 100])
    result = gaps([rows[1], rows[4]], origin, rows[-1].end)
    assert result == dict(count=3, longest=dict(start=rows[1].end.isoformat(),
                                              end=rows[4].start.isoformat(), seconds=7200))
    assert gaps(rows, origin, rows[-1].end) == dict(count=0, longest=None)


def test_return_evidence_preserves_source_and_persistence_clocks_after_gap():
    rows = observations([99, 92, 96, 99])
    latest = rows[-1]
    latest.persisted_at = latest.start
    latest.record = SimpleNamespace(observed_at=latest.start-timedelta(seconds=5),
                                    scale_observed_at=latest.start-timedelta(seconds=8),
                                    recorded_at=latest.start-timedelta(seconds=1))
    result = summarize([rows[0], rows[1], latest], [], latest.end, include_soc_evidence=True)
    assert result['return_observation']['observed_at'] == latest.record.observed_at.isoformat()
    assert result['return_observation']['persisted_at'] == latest.start.isoformat()
    assert result['segments'][-1]['soc_gaps']['longest']['seconds'] == 3600
