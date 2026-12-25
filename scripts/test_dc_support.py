from datetime import timedelta
import pytest
from dc_support import describe
from review_dc_forecast import FIRST
from score_dc_forecast import evaluate, summary


def panel(days, *points):
    at = FIRST + timedelta(days=days, minutes=5)
    result = evaluate([], at)
    for day, actual in points:
        origin = (FIRST + timedelta(days=day)).isoformat()
        result['absent'].remove(dict(origin=origin, status='missing'))
        result['starts']['missing'] -= 1
        result['starts']['present'] += 1
        score = dict(soc='scored', actual=actual, forecast=45, alternate=42,
                     multiday_nominal=45-actual, hold_initial_soc=50-actual)
        result['rows'].append(dict(origin=origin, assessed=at.isoformat(), initial=50, scores={'24': score}))
    for lead in result['by_lead']:
        result['by_lead'][lead] = summary(result['rows'], int(lead), at)
    return dict(result, assessed_at=at.isoformat())


def test_empty_and_lag():
    data = panel(0)
    assert describe(data)['24']['spaced']['issued'] is None
    data['assessed_at'] = (FIRST + timedelta(days=1, minutes=4)).isoformat()
    data['starts'].update(future=28, missing=2)
    data['absent'][1]['status'] = 'missing'
    assert describe(data)['24']['slots'] == 0


def test_spaced_before_coverage_and_reserve_boundaries():
    result = describe(panel(6, (1, 29), (2, 30), (4, 40), (5, 41)))
    day = result['24']
    assert day['slots'] == 3 and day['missing_starts'] == 1
    assert day['spaced']['issued']['n'] == 2
    assert day['spaced']['issued']['max_over'] == 15
    assert day['reserve']['issued']['n'] == 3
    assert day['conserve']['issued']['n'] == 1
    assert result['48']['slots'] == 2 and result['72']['slots'] == 1
    assert result['48']['reserve']['issued'] is None


@pytest.mark.parametrize('fault', ['duplicate', 'omitted', 'authority', 'metrics', 'early'])
def test_inconsistent_panel(fault):
    data = panel(2, (0, 39))
    if fault == 'duplicate':
        data['rows'] *= 2
    elif fault == 'omitted':
        data['absent'].pop()
    elif fault == 'authority':
        data['promotion_allowed'] = True
    elif fault == 'metrics':
        data['by_lead']['24']['issued']['n'] += 1
    else:
        data['rows'][0]['assessed'] = (FIRST + timedelta(hours=24)).isoformat()
    with pytest.raises(ValueError):
        describe(data)


def test_complete_calendar_does_not_turn_missing_starts_into_losses():
    result = describe(panel(32))
    assert [r['slots'] for r in result.values()] == [15, 10, 8]
    for row in result.values():
        assert row['slots'] == row['missing_starts']
        assert row['spaced']['issued'] is None
        assert row['reserve']['alternate'] is None
