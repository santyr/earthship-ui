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
