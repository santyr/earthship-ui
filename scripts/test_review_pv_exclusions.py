import json
import pytest
from review_pv_exclusions import review, FLAGS


def rows():
    for i in range(12):
        flags = dict.fromkeys(FLAGS, False)
        flags.update(low_input=i < 10, no_net_charge=i < 9)
        yield dict(start=f'2026-12-22T16:{5*i:02d}:00+00:00',
                   issue='2026-12-22T15:55:15+00:00', gates=flags,
                   forecast=100, input_w=50 if i < 10 else 120, seconds=285 if i < 10 else 300)


def test_overlapping_reasons_and_weighting():
    result = review(map(json.dumps, rows()))
    assert result['combinations'] == {'low_input+no_net_charge': 9, 'low_input': 1, 'eligible': 2}
    assert result['excluded_only_by']['low_input'] == 1
    assert result['excluded_only_by']['no_net_charge'] == 0
    assert result['weighted_w']['input_w'] == (50*2850 + 120*600)/3450


@pytest.mark.parametrize('change', [
    dict(seconds=284), dict(forecast=float('nan')), dict(input_w=-1), dict(gates={}),
    dict(issue='2026-12-22T16:00:01+00:00'), dict(issue='2026-12-22T15:50:00+00:00'),
    dict(start='2026-12-22T16:05:00+00:00'), dict(start='2026-12-22T16:00:01+00:00')])
def test_refuse_inconsistent_evidence(change):
    data = list(rows())
    data[0].update(change)
    with pytest.raises(ValueError):
        review(map(json.dumps, data))


def test_partial_hour():
    with pytest.raises(ValueError):
        review(map(json.dumps, list(rows())[:-1]))
