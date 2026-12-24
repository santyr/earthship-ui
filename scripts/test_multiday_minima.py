from datetime import timedelta
import pytest
from review_multiday_scores import stamp
from multiday_minima import audit

START = stamp('2026-12-01T00:00:15Z')
END = START + timedelta(hours=24)


def rows():
    items = []
    for hour in range(24):
        origin = START + timedelta(hours=hour)
        scores = {'1': dict(soc='scored', actual=39 if hour == 11 else 95)}
        if not hour:
            scores['24'] = dict(soc='scored', actual=95)
        items.append(dict(origin=origin.isoformat(), initial=90, epoch='abc',
                          assessed=END.isoformat(), scores=scores,
                          lows={'24': 62, '48': 55, '72': 50}))
    return items


def test_low_hidden_by_recharge():
    report = audit(rows(), END)[24]
    assert report['complete'] == 1
    assert report['mae'] == 23 and report['hold_mae'] == 51
    assert report['hidden_plan_ahead'] == 1
    assert report['observed_min'] == 39


def test_unknown_intermediate_and_changed_epoch():
    data = rows()
    data[4]['epoch'] = 'other'
    assert audit(data, END)[24]['complete'] == 0
    assert audit(data[:4] + data[5:], END)[24]['mae'] is None


def test_own_endpoint_must_be_scored():
    data = rows()
    del data[0]['scores']['24']
    assert audit(data, END)[24]['complete'] == 0


def test_conflicting_same_target():
    data = rows()
    data[0]['scores']['24']['actual'] = 96
    with pytest.raises(ValueError):
        audit(data, END)


@pytest.mark.parametrize('bad', [-1, 99, True, float('nan')])
def test_bad_minimum(bad):
    data = rows()
    data[0]['lows']['24'] = bad
    with pytest.raises(ValueError):
        audit(data, END)


@pytest.mark.parametrize('minimum,plan,conserve', [(40, 1, 0), (30, 1, 0), (29, 1, 1)])
def test_reserve_boundaries(minimum, plan, conserve):
    data = rows()
    data[11]['scores']['1']['actual'] = minimum
    result = audit(data, END)[24]
    assert result['hidden_plan_ahead'] == plan
    assert result['hidden_conserve'] == conserve


def test_multiple_epochs_at_same_clock_withhold_grid():
    data = rows()
    data[23]['epoch'] = 'other'
    result = audit(data, END)[24]
    assert result['incomplete_grid'] == 1 and result['complete'] == 0


def test_assessment_clock_and_duplicate_origin():
    data = rows()
    with pytest.raises(ValueError):
        audit(data + data[:1], END)
    data[0]['assessed'] = START.isoformat()
    with pytest.raises(ValueError):
        audit(data, END)


def test_unavailable_epoch_cannot_supply_readings():
    data = rows()
    data[0]['epoch'] = None
    with pytest.raises(ValueError):
        audit(data, END)
    data[0]['scores'] = {}
    result = audit(data, END)[24]
    assert result['missing_endpoint'] == 1 and result['complete'] == 0
