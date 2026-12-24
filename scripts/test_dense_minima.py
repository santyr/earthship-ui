from datetime import timedelta
import pytest
from dense_minima import evaluate
from review_multiday_scores import stamp

T = stamp('2026-12-01T00:00:00Z')
S = 'b'*64


def inputs():
    hours = [dict(at=(T+timedelta(hours=i)).isoformat(), bank=T.isoformat(), item=613,
                  source='d'*64, segments=[[0, 3600, 70, S]]) for i in range(25)]
    row = dict(origin=(T+timedelta(seconds=15)).isoformat(), stream=S, initial=70,
               scores={'24': dict(soc='scored', actual=70)}, lows={'24': 65})
    return row, hours


def test_clip_to_issue_and_target():
    row, hours = inputs()
    hours[0]['segments'] = [[0, 15, 20, S], [15, 3600, 70, S]]
    hours[7]['segments'] = [[0, 100, 70, S], [100, 150, 60, S], [150, 3600, 70, S]]
    hours[-1]['segments'] = [[0, 16, 70, S], [16, 3600, 10, S]]
    result = evaluate(row, hours, 24)
    assert result == dict(low=60, hourly=70, missing_seconds=0, error=5, hold_error=10)


def test_gap_is_visible_and_never_filled():
    row, hours = inputs()
    hours[2]['segments'][0][0] = 0.02
    assert evaluate(row, hours, 24)['missing_seconds'] == 0.02


@pytest.mark.parametrize('key,value', [('item', 5), ('bank', '2026-11-01T00:00:00Z'),
                                       ('segments', [[0, 3600, 60, 'a'*64]])])
def test_changed_source(key, value):
    row, hours = inputs()
    hours[3][key] = value
    assert evaluate(row, hours, 24) is None


def test_reject_conflicting_endpoint():
    row, hours = inputs()
    row['scores']['24']['actual'] = 65
    with pytest.raises(ValueError):
        evaluate(row, hours, 24)


def test_terminal_sample_counts_even_if_prior_interval_is_higher():
    row, hours = inputs()
    row['initial'] = 50
    row['scores']['24']['actual'] = 66
    hours[-1]['segments'] = [[0, 15, 70, S], [15, 3600, 66, S]]
    result = evaluate(row, hours, 24)
    assert result['low'] == result['hourly'] == 66
    assert result['hold_error'] == -16


def test_missing_hourly_clock_excludes_window():
    row, hours = inputs()
    hours[3]['segments'][0][0] = 16
    assert evaluate(row, hours, 24) is None


def test_unscored_endpoint_is_not_backfilled():
    row, hours = inputs()
    row['scores'] = {}
    assert evaluate(row, hours, 24) is None


def test_origin_must_match_exact_issue_clock():
    row, hours = inputs()
    row['origin'] = T.isoformat()
    with pytest.raises(ValueError):
        evaluate(row, hours, 24)
