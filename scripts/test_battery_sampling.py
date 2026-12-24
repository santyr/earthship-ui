from datetime import timedelta
import pytest
from review_multiday_scores import stamp
from battery_sampling import audit

START = stamp('2026-12-21T16:00:00Z')


def hour(i, pieces):
    return dict(at=(START+timedelta(hours=i)).isoformat(), item=1, bank=START.isoformat(),
                source='a'*64, segments=[[a,b,v,'b'*64] for a,b,v in pieces])


def test_drop_and_recovery():
    result = audit([hour(0, [(0, 1200, 80), (1200, 1400, 29), (1400, 3600, 86)]),
                    hour(1, [(0, 3600, 86)])])
    assert result['hourly_min'] == 80 and result['observed_min'] == 29
    assert result['lower_between_samples'] == 1
    assert result['observed_conserve_seconds'] == 200
    assert result['uncovered_seconds'] == 0


def test_gap_does_not_supply_sample_or_count_as_low():
    result = audit([hour(0, [(0, 15, 35), (16, 3600, 65)]),
                    dict(at=(START+timedelta(hours=1)).isoformat(), missing=True)])
    assert result['uncovered_seconds'] == 3601
    assert result['hourly_min'] is None and result['observed_min'] == 35
    assert result['observed_conserve_seconds'] == 0
    assert result['paired_hours'] == 0


def test_identity_change():
    data = [hour(0, [(0, 3600, 95)]), hour(1, [(0, 3600, 93)])]
    data[1]['segments'][0][-1] = 'c'*64
    with pytest.raises(ValueError):
        audit(data)


@pytest.mark.parametrize('pieces', [[(0, 20, 90), (19, 25, 90)], [(0, 3601, 50)],
                                   [(0, 20, float('nan'))], [(15, 15, 80)]])
def test_bad_intervals(pieces):
    with pytest.raises(ValueError):
        audit([hour(0, pieces)])


def test_midnight_early_seconds_belong_to_previous_window():
    result = audit([hour(0, [(0, 3600, 66)]),
                    hour(1, [(0, 15, 61), (15, 3600, 70)])])
    assert result['largest_hidden_drop'] == 5 and result['hourly_min'] == 66


def test_missing_hours_require_placeholders():
    with pytest.raises(ValueError):
        audit([hour(0, []), hour(2, [])])


def test_no_observations():
    result = audit([hour(0, [])])
    assert result['observed_min'] is result['hourly_min'] is result['largest_hidden_drop'] is None
    assert result['uncovered_seconds'] == 3600
