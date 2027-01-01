from copy import deepcopy
from datetime import datetime

import pytest

from heat_residual import DAY, LEADS, LIMIT_F, proposal, walk_forward
from thermal_model.heat_identification import ZONE


FIRST = datetime(2026, 11, 4, 6, tzinfo=ZONE)
LINEAGE = '3'*64


def previous(i):
    t = FIRST + i*DAY
    return dict(start=t, hours=24, lineage=LINEAGE, available=t+DAY,
                errors_f={h:[2. if h=='1' else -.25, (-1. if i < 21 else 1.)] for h in LEADS})


def fit(rows):
    return proposal(rows, at=FIRST+43*DAY, lineage=LINEAGE, first_holdout=FIRST)


def test_clipped_prior_error_respects_sign_and_support(monkeypatch):
    monkeypatch.delenv('EARTHSHIP_QUALIFICATION_FIT', raising=False)
    monkeypatch.delenv('EARTHSHIP_REMOTE_QUALIFICATION_FIT', raising=False)
    history = [previous(i) for i in range(42)]
    with pytest.raises(ValueError, match='opt-in'):
        fit(history)
    monkeypatch.setenv('EARTHSHIP_QUALIFICATION_FIT', '1')
    for prior in ([], history[1:], history[:26]+history[-1:]):
        result = fit(prior)
        assert result['status'] == 'insufficient_support' and result['offsets_f'] is None
    candidate = fit(history)
    assert candidate['latest'] == candidate['embargo']
    assert candidate['offsets_f']['1'] == [-LIMIT_F, None]
    assert candidate['offsets_f']['24'] == [.25, None]


@pytest.mark.parametrize('change', ['late','future','wrong_clock','receiver','dup','overlap','missing',
                                    'short','nan','out_of_order','unavailable','oversize'])
def test_refuses_unsupported_history(monkeypatch, change):
    monkeypatch.setenv('EARTHSHIP_QUALIFICATION_FIT','1')
    history = [previous(i) for i in range(42)]
    last = history[-1]
    if change=='late':
        last['available'] += DAY/8
    elif change=='future':
        history.append(previous(42))
    elif change=='wrong_clock':
        last['start'] += DAY/24
    elif change=='receiver':
        last['lineage'] = 'f'*64
    elif change=='dup':
        history.append(last)
    elif change=='overlap':
        last['start'] -= DAY/4
    elif change=='missing':
        del last['errors_f']['6']
    elif change=='short':
        last['hours'] = 23
    elif change=='nan':
        last['errors_f']['3'][0] = float('nan')
    elif change=='out_of_order':
        history.reverse()
    elif change=='unavailable':
        last['available'] = last['start']
    else:
        history *= 2
    with pytest.raises(ValueError):
        fit(history)


def test_bias_stays_separate_and_late_labelling_does_not_leak(monkeypatch):
    monkeypatch.setenv('EARTHSHIP_QUALIFICATION_FIT','1')
    def sample(i):
        x = previous(i)
        return dict(date=x['start'].date().isoformat(), origin=x['start'], hours=24,
                    first_day_known=x['available'], arms={'glass':{'lead_error_f': x['errors_f']}})
    cases = [sample(i) for i in range(44)]
    inputs = deepcopy(cases)
    def run():
        return walk_forward(cases, lineage=LINEAGE, first_holdout=FIRST, guard=lambda:None)
    result = run()
    assert inputs == cases and result['selection_allowed'] is False
    past, current = result['diagnostics'][-2:]
    assert past['shifted_error_f'] is None
    assert current['shifted_error_f']['1'] == [1.5, 1.]
    cases[-1]['arms']['glass']['lead_error_f']['1'][0] += 5.
    changed = run()['diagnostics'][-1]
    assert changed['inputs'] == current['inputs'] and changed['offsets_f'] == current['offsets_f']
    assert changed['shifted_error_f']['1'] == [6.5, 1.]
    cases[41]['first_day_known'] += DAY
    assert run()['diagnostics'][-1]['offsets_f'] is None
    cases[41]['first_day_known'] -= DAY
    cases[41]['hours'] = 23
    assert run()['diagnostics'][-1]['count'] == 41
