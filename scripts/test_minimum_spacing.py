from datetime import datetime, timedelta, timezone
import pytest
from minimum_spacing import review

T = datetime(2026, 11, 1, tzinfo=timezone.utc)
H = timedelta(hours=1)


def record(n, error=2):
    return T+n*H, dict(error=error, hold_error=4, low=70, missing_seconds=1)


def test_shared_endpoint_is_overlap_and_missing_does_not_shift_selection():
    samples = [record(0), record(24), (T+25*H, None), record(26), record(50)]
    result = review(samples, 24, T+74*H)
    assert result['ordered']['selected'] == 3
    assert result['ordered']['matched'] == 2
    assert result['ordered']['bias'] == 2
    assert len(result['phases']) == 25
    assert result['phases'][0] == result['ordered']
    assert sum(r['matched'] for r in result['phases']) == 4


def test_fixed_clock_does_not_compress_missing_issues():
    result = review([record(0), record(26), record(50, -3)], 24, T+74*H)
    assert result['ordered']['matched'] == 2
    assert result['phases'][0]['bias'] == -.5
    assert result['phases'][0]['mae'] == 2.5
    assert result['phases'][1]['matched'] == 1
    assert result['phases'][2]['bias'] is None


def test_immature_and_unmeasured():
    result = review([(T, None), record(1)], 24, T+24*H)
    assert result['ordered']['selected'] == 1
    assert result['ordered']['matched'] == 0
    assert result['ordered']['mae'] is None


@pytest.mark.parametrize('rows', [[record(1), record(0)], [record(0)]*2,
                                  [record(0), record(.5)], [record(0, float('nan'))]])
def test_bad_input(rows):
    with pytest.raises(ValueError):
        review(rows, 24, T+72*H)
